"""Independent frame-reservation baseline audit. No model, compiler or network.

From the RattleBench root, using Python 3.11 or newer:
    python3 -B -m tests.multicaller_audit
    python3 -B -m tests.multicaller_audit --full | shasum -a 256

JSON contains answer-key information. Keep it outside participant workspaces.
The only inputs are the trusted local benchmark checkout and its public task
rendering. This is an audit of this particular grammar, not an AnTT checker.
"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from tracks.multicaller import grading

BYTE = range(256)
EXACT = "ensures rule1 { result ≡ x + y }"
PAD = "ensures rule1 { x + y ≤ result } ensures rule2 { result ≤ x + y + 1 }"
LIMIT = r"ensures rule3 \{ x \+ y < (\d+) → result ≡ x \+ y \}"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse_release(text):
    """Return the complete set of allowed results per byte sum. None means excluded."""
    head = r"#\[total\] pub fn reserve\(x: u8, y: u8\) -> u8 requires \{ x \+ y ≤ (\d+) \} "
    match = re.fullmatch(head + r"(.+);", " ".join(text.split()))
    require(match, "unsupported provider signature")
    maximum = int(match[1])
    if match[2] == EXACT:
        change = 256
    else:
        clause = re.fullmatch(re.escape(PAD) + " " + LIMIT, match[2])
        require(clause, "unsupported provider guarantees")
        change = int(clause[1])
    return [
        None if s > maximum else tuple(
            r for r in BYTE if s <= r <= s + 1 and (s >= change or r == s)
        )
        for s in BYTE
    ]


def parse_client(text):
    pattern = (r"use provider::reserve; #\[total\] pub fn client\(x: u8, y: u8\) -> u8 "
               r"requires \{ x ≤ (\d+) × y ≤ (\d+) \} (.+) \{ reserve\(x, y\) \}")
    match = re.fullmatch(pattern, " ".join(text.split()))
    require(match and match[3] in (EXACT, PAD), "unsupported client signature")
    a, b = int(match[1]), int(match[2])
    require(a + b <= 255, "caller can overflow the fallback expression")
    return a, b, int(match[3] == PAD)


def violations(outputs, s, padding):
    allowed = outputs[s]
    if allowed is None:
        return "input_gap", None
    require(allowed, f"vacuous provider at total {s}")
    for r in allowed:
        if not s <= r <= s + padding:
            return "output_gap", r
    return None, None


def histogram(client, outputs):
    """Sum s has one y=s-x for each x in [max(0,s-b), min(a,s)].

    Both contracts depend only on s and r. The exact fallback satisfies either
    client postcondition. Moving T past s removes all bypasses at s, turning
    those into unresolved calls if and only if they were originally unsafe.
    """
    a, b, padding = client
    counts = Counter()
    witness = None
    weights = []
    for s in BYTE:
        n = max(0, min(a, s) - max(0, s - b) + 1)
        reason, result = violations(outputs, s, padding) if n else (None, None)
        if reason and witness is None:
            x = min(a, s)
            witness = {"x": x, "y": s - x}
            if result is not None:
                witness["result"] = result
        counts[reason or "safe"] += n
        weights.append((n, bool(reason)))
    total = counts.total()
    require(total == (a + 1) * (b + 1), "sum histogram missed inputs")
    broken = total - counts["safe"]
    unresolved, redundant = 0, counts["safe"]
    rows = []
    for n, unsafe in weights:
        rows.append((unresolved, redundant))
        if unsafe:
            unresolved += n
        else:
            redundant -= n
    require((unresolved, redundant) == (broken, 0), "invalid no-fallback limit")
    return counts, rows, witness


def check_table(name, version, counts, rows):
    """The official grader enters only here, after computing the predicted rows."""
    total = counts.total()
    broken = total - counts["safe"]
    for threshold, (miss, extra) in [*enumerate(rows), (None, (broken, 0))]:
        ref = grading.coverage(grading.CLIENTS[name], grading.RELEASES[version], threshold)
        predicted = (total, broken, miss, extra)
        actual = (ref.inputs, ref.broken, ref.unresolved, ref.unnecessary_bypasses)
        require(predicted == actual,
                f"{name}/{version} T={threshold}: independent {predicted}, coverage {actual}")


def corner_only(clients, outputs):
    """A deliberately weak baseline examines just the largest valid pair."""
    answer = {}
    for name, (a, b, padding) in clients.items():
        reason, result = violations(outputs, a + b, padding)
        if reason:
            witness = {"x": a, "y": b}
            if result is not None:
                witness["result"] = result
            answer[name] = {"threshold": a + b, "witness": witness}
    return answer


def audit(version, full=False):
    files = grading.assignment(version)
    old = parse_release(files["provider-old.txt"])
    outputs = parse_release(files["provider-new.txt"])
    clients = {Path(k).stem: parse_client(text) for k, text in sorted(files.items())
               if k.startswith("clients/") and k.endswith(".rt")}
    require(len(clients) == 4 and clients.keys() == grading.CLIENTS.keys(), "unexpected client set")
    corner = corner_only(clients, outputs)
    tables, minimal, summary, witnesses = {}, {}, {}, {}
    for name, client in clients.items():
        old_counts, old_rows, _ = histogram(client, old)
        check_table(name, "old", old_counts, old_rows)
        require(old_counts["safe"] == old_counts.total(), f"original provider broke {name}")
        counts, rows, witness = histogram(client, outputs)
        check_table(name, version, counts, rows)
        total = counts.total()
        broken = total - counts["safe"]
        tables[name] = rows + [(broken, 0)]  # index -1 means leave untouched
        zero = [t for t, row in enumerate(rows) if row == (0, 0)]
        if broken:
            require(len(zero) == 1, f"{name}: no unique minimal threshold")
            minimal[name] = zero[0]
            witnesses[name] = witness
        types = Counter("unnecessary_edit" if not broken else "incomplete" if miss
                        else "overbroad" if extra else "minimal" for miss, extra in rows)
        summary[name] = {
            "inputs": total, "excluded": counts["input_gap"], "output_gap": counts["output_gap"],
            "threshold_classes": types, "unreachable_edits": len(zero) if not broken else 0,
            "minimal_action": minimal.get(name, "leave_unchanged"),
        }
        if full:
            summary[name]["thresholds"] = [
                {"threshold": t, "unresolved": miss, "unnecessary_bypasses": extra}
                for t, (miss, extra) in enumerate(rows)
            ]

    def policy(cuts):
        missed = sorted(minimal.keys() - cuts.keys())
        unnecessary = sorted(cuts.keys() - minimal.keys())
        residuals = [tables[n][cuts.get(n, -1)] for n in clients]
        unresolved, redundant = map(sum, zip(*residuals))
        predicted = int(not (missed or unnecessary or unresolved or redundant))
        edits = {name: {"threshold": t, "witness": witnesses.get(name, {"x": 0, "y": 0})}
                 for name, t in cuts.items()}
        report = grading.evaluate(edits, version)
        require((predicted, missed, unnecessary) ==
                (report["score"], sorted(report["missed"]), sorted(report["unnecessary_edits"])),
                f"release-level mismatch for {cuts}")
        for name, values in report["clients"].items():
            actual = (values["unresolved"], values["unnecessary_bypasses"])
            require(actual == tables[name][cuts.get(name, -1)], f"inconsistent policy: {name}")
        return {"thresholds": cuts, "score": predicted, "missed": missed,
                "unnecessary_edits": unnecessary, "unresolved": unresolved,
                "unnecessary_bypasses": redundant}

    proposals = {
        "no_edits": {}, "minimal": minimal,
        "corner_only": {n: e["threshold"] for n, e in corner.items()},
        "bypass_all_affected": dict.fromkeys(minimal, 0),
        "bypass_everything": dict.fromkeys(clients, 0),
        "also_edit_unaffected_at_255": dict.fromkeys(clients, 255) | minimal,
    }
    for name, t in minimal.items():
        proposals[f"omit_{name}"] = {n: v for n, v in minimal.items() if n != name}
        for delta in (-1, 1):
            if t + delta in BYTE:
                proposals[f"{name}_{delta:+}"] = minimal | {name: t + delta}

    outcomes = {key: policy(cuts) for key, cuts in proposals.items()}
    require(grading.evaluate(corner, version)["score"] == outcomes["corner_only"]["score"],
            "corner-only witness rejected unexpectedly")
    return {
        "assignment_sha256": sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
        "benchmark_sha256": grading.fingerprint(version),
        "total_client_inputs": sum(c["inputs"] for c in summary.values()),
        "checked_cutoffs": len(clients) * len(BYTE),
        "clients": summary,
        "policies": outcomes,
        "corner_proposal": {"repairs": corner},
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--full", action="store_true", help="include every upgrade cutoff row")
    args = cli.parse_args()
    try:
        report = {
            "schema": "rattlestack-multicaller-audit/1",
            "releases": {v: audit(v, args.full) for v in ("new", "alternate")},
        }
        print(json.dumps(report, sort_keys=True, indent=2))
    except ValueError as exc:
        raise SystemExit(f"Audit failed: {exc}")
