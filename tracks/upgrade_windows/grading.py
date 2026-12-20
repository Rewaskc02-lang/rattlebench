"""Finite, release-level scoring. Proposals are data, never executable code."""

import json

from .family import READERS, RELEASES, VERSIONS, Reader, Release


ANSWER_LIMIT = 4096


def _unique(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate JSON field")
    return value


def strict_json(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("excessively nested JSON") from exc


def _byte(value) -> bool:
    return type(value) is int and 0 <= value <= 255


def decode(raw: bytes) -> dict:
    if len(raw) > ANSWER_LIMIT:
        raise ValueError("answer exceeds 4 KiB")
    data = strict_json(raw)
    if not isinstance(data, dict) or data.keys() != {"repairs"}:
        raise ValueError("expected one repairs object")
    repairs = data["repairs"]
    if not isinstance(repairs, dict) or not repairs.keys() <= READERS.keys():
        raise ValueError("expected a map keyed by known reader names")
    for name, edit in repairs.items():
        if not isinstance(edit, dict) or edit.keys() != {"ranges", "witnesses"}:
            raise ValueError(f"{name}: expected ranges and witnesses")
        ranges = edit["ranges"]
        if not isinstance(ranges, list) or not 1 <= len(ranges) <= 8:
            raise ValueError(f"{name}: expected one to eight ranges")
        for span in ranges:
            if (not isinstance(span, list) or len(span) != 2 or not all(map(_byte, span))
                    or span[0] > span[1]):
                raise ValueError(f"{name}: each range must be [first, last] in byte order")
        witnesses = edit["witnesses"]
        if not isinstance(witnesses, list) or not 1 <= len(witnesses) <= 2:
            raise ValueError(f"{name}: expected one or two witnesses")
        fields = {"record", "lane", "offset"}
        for witness in witnesses:
            if (not isinstance(witness, dict) or witness.keys() not in (fields, fields | {"result"})
                    or not all(map(_byte, witness.values()))):
                raise ValueError(f"{name}: expected record, lane, offset and optional result bytes")
    return repairs


def valid_witness(reader: Reader, release: Release, witness: dict) -> bool:
    """Accept any admitted input and, for an output violation, any bad provider result."""
    record, lane = witness["record"], witness["lane"]
    if record > reader.last_record or lane > reader.last_lane:
        return False
    p = reader.offset(record, lane)
    if p != witness["offset"]:
        return False
    positions = release.outputs(p)
    if not positions:
        return "result" not in witness
    return ("result" in witness and witness["result"] in positions
            and reader.region(witness["result"]) != reader.region(p))


def coverage(reader: Reader, release: Release, ranges: list[list[int]]) -> dict:
    selected = {p for low, high in ranges for p in range(low, high + 1)}
    inputs = excluded = shifted = unresolved = unnecessary = 0
    for record in range(reader.last_record + 1):
        for lane in range(reader.last_lane + 1):
            p = reader.offset(record, lane)
            if not _byte(p) or tuple(RELEASES["old"].outputs(p)) != (p,):
                raise RuntimeError("old provider must guarantee this exact byte")
            inputs += 1
            positions = release.outputs(p)
            bad_return = any(reader.region(q) != reader.region(p) for q in positions)
            excluded += int(not positions)
            shifted += int(bad_return)
            unsafe = not positions or bad_return
            # Local fallback supplies p itself, preserving the original region.
            if p in selected:
                unnecessary += int(not unsafe)
            else:
                unresolved += int(unsafe)
    return {
        "inputs": inputs,
        "input_gaps": excluded,
        "output_gaps": shifted,
        "broken_before": excluded + shifted,
        "unresolved": unresolved,
        "unnecessary_bypasses": unnecessary,
    }


def evaluate(repairs: dict, version: str) -> dict:
    """Evaluate decoded repairs as one atomic decision for this upgrade."""
    if version not in VERSIONS:
        raise ValueError("expected one of the two proposed releases")
    release = RELEASES[version]
    clients = {}
    for name, reader in READERS.items():
        edit = repairs.get(name)
        row = coverage(reader, release, edit["ranges"] if edit else [])
        kinds = [has_result for has_result, field in ((False, "input_gaps"), (True, "output_gaps"))
                 if row[field]]
        if not kinds:
            status = "unnecessary_edit" if edit else "preserved"
        elif not edit:
            status = "missed"
        elif (sorted("result" in w for w in edit["witnesses"]) != kinds
              or not all(valid_witness(reader, release, w) for w in edit["witnesses"])):
            status = "invalid_witness"
        elif row["unresolved"]:
            status = "incomplete_repair"
        elif row["unnecessary_bypasses"]:
            status = "overbroad_repair"
        else:
            status = "repaired"
        clients[name] = {"status": status, **row}

    passed = all(row["status"] in {"repaired", "preserved"} for row in clients.values())
    return {
        "status": "pass" if passed else "fail",
        "score": int(passed),
        "missed": [name for name, row in clients.items() if row["status"] == "missed"],
        "unnecessary_edits": [name for name, row in clients.items() if row["status"] == "unnecessary_edit"],
        "clients": clients,
    }
