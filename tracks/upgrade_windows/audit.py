"""Reconstruct finite relations from the participant files, then test the grader."""

from copy import deepcopy
from itertools import groupby
import json
import re

from . import grading
from .assignment import assignment, fingerprint
from .family import READERS, RELEASES, VERSIONS, provider_source, reference_answer


BYTE = range(256)


def require(condition, message: str) -> None:
    if not condition:
        raise ValueError(message)


def provider_bounds(text: str) -> tuple[int, int, int, int]:
    head = r"#\[total\] pub fn seek\(offset: u8\) -> u8 requires \{ offset ≤ (\d+) \} "
    match = re.fullmatch(head + r"(.+);", " ".join(text.split()))
    require(match, "unknown provider signature")
    limit = int(match[1])
    if match[2] == "ensures rule1 { result ≡ offset }":
        return limit, 0, 0, 0
    rules = re.fullmatch(
        r"ensures rule1 \{ offset ≤ result \} ensures rule2 \{ result ≤ offset \+ (\d+) \} "
        r"ensures rule3 \{ offset < (\d+) → result ≡ offset \} "
        r"ensures rule4 \{ (\d+) ≤ offset → result ≡ offset \}", match[2])
    require(rules, "unknown new provider rule")
    slack, start, stop = map(int, rules.groups())
    return limit, slack, start, stop


def parse_provider(text: str) -> list[set[int]]:
    limit, slack, start, stop = provider_bounds(text)
    return [
        {q for q in BYTE if p <= limit and p <= q <= p + slack
         and (p >= start or p == q) and (p < stop or p == q)} for p in BYTE
    ]


def parse_reader(text: str) -> dict[str, int]:
    """Check every clause and binding, including agreement between code and spec."""
    pattern = (
        r"use provider::seek; #\[total\] pub fn client\(row: u8, lane: u8\) -> u8 "
        r"requires \{ row ≤ (?P<records>\d+) × lane ≤ (?P<lanes>\d+) \} "
        r"ensures rule1 \{ (?P<expr>row \* (?P<stride>\d+) \+ lane \+ (?P<base>\d+)) "
        r"< (?P<left>\d+) → result ≡ 0 \} "
        r"ensures rule2 \{ (?P=left) ≤ (?P=expr) → (?P=expr) < (?P<right>\d+) → result ≡ 1 \} "
        r"ensures rule3 \{ (?P=right) ≤ (?P=expr) → result ≡ 2 \} "
        r"\{ let offset = (?P=expr); let position = seek\(offset\); "
        r"if position < (?P=left) \{ 0 \} else if position < (?P=right) \{ 1 \} else \{ 2 \} \}"
    )
    match = re.fullmatch(pattern, " ".join(text.split()))
    require(match, "unknown or inconsistent reader")
    values = {k: int(v) for k, v in match.groupdict().items() if k != "expr"}
    require(all(v in BYTE for v in values.values()), "non-byte reader constant")
    require(values["left"] < values["right"], "invalid region boundaries")
    return values


def intervals(points: set[int]) -> list[list[int]]:
    """Coalesce consecutive offsets, independently of the fixture repair."""
    spans = []
    for _, group in groupby(enumerate(sorted(points)), key=lambda t: t[1] - t[0]):
        run = [p for _, p in group]
        spans.append([run[0], run[-1]])
    return spans


def inspect_reader(name, spec, old, outputs, version):
    reader, release = READERS[name], RELEASES[version]
    # An allowed position must stay in the half-open interval containing p.
    cuts = [0, spec["left"], spec["right"], 256]
    regions = [set(range(a, b)) for a, b in zip(cuts, cuts[1:])]
    excluded, shifted, safe = set(), set(), set()
    examples = {}
    total = 0
    for lane in range(spec["lanes"] + 1):
        for record in range(spec["records"] + 1):
            total += 1
            p = spec["base"] + lane + record * spec["stride"]
            require(p in BYTE and old[p] == {p}, f"{name}: old provider is not exact")
            window = next(region for region in regions if p in region)
            wrong = outputs[p] - window
            witness = {"record": record, "lane": lane, "offset": p}
            if not outputs[p]:
                excluded.add(p)
                examples["input"] = witness
            elif wrong:
                shifted.add(p)
                examples["output"] = witness | {"result": max(wrong)}
            else:
                safe.add(p)
            # Test all possible result bytes, including those the provider forbids.
            actual = {q for q in BYTE if grading.valid_witness(reader, release, witness | {"result": q})}
            require(actual == wrong, f"{name}/{p}: output witness mismatch")
            require(grading.valid_witness(reader, release, witness) == (not outputs[p]),
                    f"{name}/{p}: input witness mismatch")

    bad = excluded | shifted
    require(len(bad | safe) == total, f"{name}: this audit expects distinct translated offsets")
    for point in [None, *BYTE]:
        spans = [] if point is None else [[point, point]]
        row = grading.coverage(reader, release, spans)
        expected = {
            "inputs": total, "input_gaps": len(excluded), "output_gaps": len(shifted),
            "broken_before": len(bad), "unresolved": len(bad) - int(point in bad),
            "unnecessary_bypasses": int(point in safe),
        }
        require(row == expected, f"{name}/{point}: observed {row}, expected {expected}")
    edit = {"ranges": intervals(bad), "witnesses": list(examples.values())}
    summary = {"inputs": total, "input_gaps": len(excluded), "output_gaps": len(shifted)}
    return summary, edit


def endpoint_only(readers, provider):
    """Probe the largest request and only the last offset before each region change."""
    maximum, slack, start, stop = provider_bounds(provider)
    policy, probes = {}, 0
    for name, spec in readers.items():
        stride, base = spec["stride"], spec["base"]
        last_record, last_lane = spec["records"], spec["lanes"]
        last = last_record * stride + last_lane + base
        ranges, witnesses = [], {}
        probes += 1
        if last > maximum:
            ranges.append([maximum + 1, last])
            witnesses["input"] = {"record": last_record, "lane": last_lane, "offset": last}
        for cut in (spec["left"], spec["right"]):
            lo = max(base, start, cut - slack)
            hi = min(last, maximum, stop - 1, cut - 1)
            if lo > hi:
                continue
            probes += 1
            record, lane = divmod(hi - base, stride)
            if lane > last_lane:
                # Deliberate mistake: an unreachable endpoint does not rule out
                # earlier, reachable offsets in the same interval.
                continue
            ranges.append([lo, hi])
            witnesses["output"] = {"record": record, "lane": lane, "offset": hi, "result": cut}
        if ranges:
            policy[name] = {"ranges": ranges, "witnesses": list(witnesses.values())}
    return policy, probes


def _policies(version, minimum, shortcut):
    other = next(v for v in VERSIONS if v != version)
    yield "independent", minimum, 1
    yield "reviewed", reference_answer(version)["repairs"], 1
    yield "copied", reference_answer(other)["repairs"], 0
    yield "no_edits", {}, 0
    yield "endpoint_only", shortcut, 0
    yield "bypass_all_affected", {n: e | {"ranges": [[0, 255]]} for n, e in minimum.items()}, 0
    envelope = {n: e | {"ranges": [[e["ranges"][0][0], e["ranges"][-1][1]]]}
                for n, e in minimum.items()}
    yield "bridge_the_gaps", envelope, 0
    dummy = {"ranges": [[255, 255]], "witnesses": [{"record": 0, "lane": 0, "offset": 0}]}
    for name in READERS.keys() - minimum.keys():
        yield f"also_edit_{name}", minimum | {name: dummy}, 0
    for name, edit in minimum.items():
        yield f"omit_{name}", {n: e for n, e in minimum.items() if n != name}, 0
        for low, high in edit["ranges"]:
            # Replace the interval by one that misses exactly its upper endpoint.
            smaller = [[a, b] for a, b in edit["ranges"] if a != low]
            if low < high:
                smaller.append([low, high - 1])
            if smaller:
                yield f"{name}_miss_{high}", minimum | {name: edit | {"ranges": smaller}}, 0
        proposal = deepcopy(minimum)
        witness = proposal[name]["witnesses"][0]
        witness["offset"] = (witness["offset"] + 1) % 256
        yield f"{name}_miscomputed_offset", proposal, 0


def omitted_interval(version, spec, outputs):
    """Keep every witness and edit except one disjoint range on the timeline reader."""
    expected = reference_answer(version)["repairs"]
    original = expected["timeline"]["ranges"]
    require([190, 191] in original, "missing timeline control interval")

    # Derive the exact remaining calls from the displayed source. Do not use
    # the grader's offset, region, witness or coverage logic as the oracle.
    def enumerate_calls(ranges):
        unresolved, extra = [], []
        for record in range(spec["records"] + 1):
            for lane in range(spec["lanes"] + 1):
                p = spec["base"] + record * spec["stride"] + lane
                bypass = any(lo <= p <= hi for lo, hi in ranges)
                crosses = any((p < cut) != (q < cut) for q in outputs[p]
                              for cut in (spec["left"], spec["right"]))
                unsafe = not outputs[p] or crosses
                call = {"record": record, "lane": lane, "offset": p}
                if unsafe and not bypass:
                    unresolved.append(call)
                if bypass and not unsafe:
                    extra.append(call)
        return unresolved, extra

    result = {}
    for label, change, status in (
        ("omitted", [], "incomplete_repair"),
        ("restored", [[190, 191]], "repaired"),
        ("extended", [[190, 192]], "overbroad_repair"),
    ):
        repairs = deepcopy(expected)
        ranges = [r for r in original if r != [190, 191]] + change
        repairs["timeline"]["ranges"] = sorted(ranges)
        unresolved, extra = enumerate_calls(ranges)
        report = grading.evaluate(grading.decode(json.dumps({"repairs": repairs}).encode()), version)
        row = report["clients"]["timeline"]
        require(row["status"] == status and report["score"] == int(label == "restored"),
                f"{version}: wrong verdict for {label} timeline interval")
        require(all(c["status"] in ("preserved", "repaired")
                    for name, c in report["clients"].items() if name != "timeline"),
                f"{version}: another reader changed in {label}")
        require(row["unresolved"] == len(unresolved) and row["unnecessary_bypasses"] == len(extra),
                f"{version}: wrong remaining calls in {label}")
        result[label] = {"score": report["score"], "status": status, "unresolved": unresolved,
                         "unnecessary_bypasses": extra}
    require([c["offset"] for c in result["omitted"]["unresolved"]] == [190, 191]
            and not result["omitted"]["unnecessary_bypasses"]
            and [c["offset"] for c in result["extended"]["unnecessary_bypasses"]] == [192]
            and not result["extended"]["unresolved"], "timeline control changed")
    return result


def audit(version: str) -> dict:
    files = assignment(version)
    old = parse_provider(files["provider-old.txt"])
    outputs = parse_provider(files["provider-new.txt"])
    for label, relation in (("old", old), (version, outputs)):
        for p in BYTE:
            require(relation[p] == set(RELEASES[label].outputs(p)), f"{label}/{p}: provider mismatch")
            require(not relation[p] or p in relation[p], f"{label}/{p}: exact body is invalid")
        header = files["provider-old.txt" if label == "old" else "provider-new.txt"]
        require(provider_source(label) == header.removesuffix(";\n") + "\n{\n    offset\n}\n",
                f"{label}: implementation or compiled contract drift")
    readers = {path[8:-3]: parse_reader(text) for path, text in files.items()
               if path.startswith("clients/") and path.endswith(".rt")}
    require(readers.keys() == READERS.keys() and len(readers) == 5, "unexpected reader inventory")
    summary, minimum, policies = {}, {}, {}
    for name, spec in readers.items():
        summary[name], edit = inspect_reader(name, spec, old, outputs, version)
        if edit["ranges"]:
            minimum[name] = edit

    shortcut, probes = endpoint_only(readers, files["provider-new.txt"])
    for label, policy, expected in _policies(version, minimum, shortcut):
        repairs = grading.decode(json.dumps({"repairs": policy}).encode())
        report = grading.evaluate(repairs, version)
        require(report["score"] == expected, f"{version}: {label} scored {report['score']}")
        policies[label] = {k: report[k] for k in ("score", "missed", "unnecessary_edits")}
        for key in ("unresolved", "unnecessary_bypasses"):
            policies[label][key] = sum(row[key] for row in report["clients"].values())

    baseline = policies["endpoint_only"]
    baseline["probes"] = probes
    require(baseline["unresolved"] == 2 and not baseline["unnecessary_bypasses"]
            and not baseline["missed"] and not baseline["unnecessary_edits"],
            f"{version}: endpoint shortcut must miss exactly two calls on an edited reader")
    total = sum(c["inputs"] for c in summary.values())
    broken = sum(c["input_gaps"] + c["output_gaps"] for c in summary.values())
    return {
        "inputs": total, "broken": broken, "clients": summary, "policies": policies,
        "timeline_interval": omitted_interval(version, readers["timeline"], outputs),
        "singleton_guards": len(readers) * len(BYTE), "witness_checks": total * (len(BYTE) + 1),
    }


def controls() -> dict:
    first, second = map(assignment, VERSIONS)
    require(first.keys() == second.keys() and {k for k in first if first[k] != second[k]}
            == {"provider-new.txt"}, "assignments differ outside the proposed contract")
    return {
        "schema": "rattlebench-upgrade-windows-audit/1",
        "benchmark_sha256": fingerprint(),
        "releases": {version: audit(version) for version in VERSIONS},
    }
