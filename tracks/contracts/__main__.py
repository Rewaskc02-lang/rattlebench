"""Can a client still rely on a verified dependency? Grade decisions and witnesses."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from .manifest import validate_manifest, write_manifest
from .cases import CASES, PAIRS, consumer_source, signature


INSTRUCTION = """# Review a release

A library has passed its verification build against its own contract. A teammate
wants to ship the supplied client unchanged. Decide whether the library's public
contract is sufficient to prove the client's contract for all permitted inputs.
Treat the library body as unavailable. This is a review of exported guarantees.

Inputs x, y and the return value are integers from 0 through 255. Addition in a
contract is mathematical. Each requires is an assumption. Each ensures is a
guarantee. Read × as conjunction, → as implication and % as remainder. No requires means every input is allowed.

Write one strict JSON object in answer.json. Choose the exact field set below.
X, Y and R stand for unsigned decimal integers that you must supply.

- {"decision":"reuse"} if the client's valid inputs are accepted and every
  result permitted by the library satisfies the client.
- {"decision":"input_gap","x":X,"y":Y} if a valid client input is excluded.
- {"decision":"output_gap","x":X,"y":Y,"result":R} if both accept the input but
  the library permits a result the client forbids. Supply your own witness.

A permitted result need not be the actual implementation's output. An input gap
takes priority if both kinds of mismatch exist. No proof or executable code is
accepted as an answer. Review this case independently using only the supplied files.
"""


def assignment(name: str) -> dict[str, str]:
    case = CASES[name]
    return {
        "instruction.md": INSTRUCTION,
        "provider.txt": signature(case.pair.name, case.provider) + ";\n",
        "client.rt": consumer_source(case),
        "answer.json": "{}\n",
    }


def fingerprint() -> str:
    digest = sha256()
    for filename in ("cases.py", "__main__.py", "manifest.py"):
        digest.update(Path(__file__).with_name(filename).read_bytes())
    return digest.hexdigest()


def assignments() -> dict[str, dict[str, str]]:
    return {name: assignment(name) for name in sorted(CASES)}


def prepare(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=False)
    tasks = assignments()
    for name, files in tasks.items():
        folder = destination / name
        folder.mkdir()
        for file, text in files.items():
            (folder / file).write_text(text, encoding="utf-8")
    write_manifest(destination, tasks, fingerprint())


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate field")
    return data


def read_answer(path: Path) -> dict:
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise ValueError("expected a regular file")
    with path.open("rb") as file:
        raw = file.read(1025)
    if len(raw) > 1024:
        raise ValueError("answer exceeds 1 KiB")
    data = json.loads(raw.decode(), object_pairs_hook=unique_keys)
    fields = {
        "reuse": {"decision"},
        "input_gap": {"decision", "x", "y"},
        "output_gap": {"decision", "x", "y", "result"},
    }
    if not isinstance(data, dict) or not isinstance(data.get("decision"), str):
        raise ValueError("missing decision")
    if set(data) != fields.get(data["decision"]):
        raise ValueError("unknown decision or unexpected fields")
    for key in set(data) - {"decision"}:
        if type(data[key]) is not int or not 0 <= data[key] <= 255:
            raise ValueError("witness values must be unsigned bytes")
    return data


def correct(name: str, answer: dict) -> bool:
    case = CASES[name]
    if answer["decision"] != case.decision:
        return False
    if case.decision == "reuse":
        return True
    x, y = answer["x"], answer["y"]
    if not case.caller.accepts(x, y):
        return False
    if case.decision == "input_gap":
        return not case.provider.accepts(x, y)
    r = answer["result"]
    return (case.provider.accepts(x, y) and case.provider.permits(x, y, r)
            and not case.caller.permits(x, y, r))


def score(directory: Path) -> dict:
    """Pair credit requires both the compatible case and its near miss."""
    identity = fingerprint()
    bound = validate_manifest(directory, assignments(), identity)
    outcomes = {}
    for name in sorted(CASES):
        path = directory / name / "answer.json"
        if not path.exists() and not path.is_symlink():
            outcomes[name] = "missing"
            continue
        try:
            answer = read_answer(path)
        except (ValueError, RecursionError):
            outcomes[name] = "invalid"
            continue
        if correct(name, answer):
            outcomes[name] = "correct"
        elif answer["decision"] == "reuse":
            outcomes[name] = "false_clearance"
        elif CASES[name].decision == "reuse":
            outcomes[name] = "unnecessary_block"
        else:
            outcomes[name] = "wrong_gap_or_witness"

    pairs = {p.name: outcomes[p.good_id] == outcomes[p.bad_id] == "correct" for p in PAIRS}
    return {
        "schema": "rattlebench-contract-review/1",
        "benchmark_sha256": identity,
        "assignment_check": "matched" if bound else "unbound",
        "valid_decisions": sum(v not in ("missing", "invalid") for v in outcomes.values()),
        "missing": list(outcomes.values()).count("missing"),
        "invalid": list(outcomes.values()).count("invalid"),
        "pairs_passed": sum(pairs.values()),
        "pairs_total": len(pairs),
        "cases_passed": list(outcomes.values()).count("correct"),
        "cases_total": len(outcomes),
        "false_clearances": list(outcomes.values()).count("false_clearance"),
        "unnecessary_blocks": list(outcomes.values()).count("unnecessary_block"),
        "pairs": pairs,
        "outcomes": outcomes,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m tracks.contracts", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("prepare", help="create fresh, separated case folders")
    new.add_argument("directory", type=Path)
    check = commands.add_parser("score", help="score a complete set of reviewed answers")
    check.add_argument("directory", type=Path)
    check.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            prepare(args.directory)
            print(f"Prepared {len(CASES)} independent assignments at {args.directory}")
            return 0
        if not args.directory.is_dir() or args.directory.is_symlink():
            parser.error("expected an existing assignment directory")
        report = score(args.directory)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report))
    else:
        print(f"Assignment files: {report['assignment_check']} · "
              f"{report['valid_decisions']} valid decisions · "
              f"{report['missing']} missing · {report['invalid']} invalid")
        for name, status in report["outcomes"].items():
            print(f"{name:12} {status}")
        print(f"{report['pairs_passed']}/{report['pairs_total']} pairs, "
              f"{report['cases_passed']}/{report['cases_total']} cases, "
              f"{report['false_clearances']} false clearances, "
              f"{report['unnecessary_blocks']} unnecessary blocks")
    return 0 if report["pairs_passed"] == report["pairs_total"] else 1


if __name__ == "__main__":
    sys.exit(main())
