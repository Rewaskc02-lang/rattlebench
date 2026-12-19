"""The local RattleBench CLI. No service, model credentials or upload step."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from .engine import InvalidAnswer, MAX_BYTES, ROOT, TASKS, catalog, starter, verify


def prompt(task: str) -> str:
    instructions = (TASKS / task / "instruction.md").read_text(encoding="utf-8")
    return instructions + """
Edit only the body of the function in solution.rt. Replace // TODO with a
single Rattle expression. Use the parameters, decimal literals, parentheses,
arithmetic (+, -, *, %), comparisons and if/else blocks. No imports, helper
functions or manual tactics. The verifier supplies the automatic proof tactic.
Keep every contract, the signature and the outer braces exactly as provided.
Do not consult the reference solutions or modify the verifier.
"""


def start(task: str, directory: Path) -> None:
    # Keep reference solutions out of the agent's working directory.
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "instruction.md").write_text(prompt(task), encoding="utf-8")
    (directory / "solution.rt").write_text(starter(task), encoding="utf-8")


def evaluate(task: str, path: Path, workspace: Path) -> dict:
    record = {"task": task, "contract_sha256": sha256(starter(task).encode()).hexdigest()}
    before = time.monotonic()
    try:
        if path.is_symlink() or not path.is_file():
            raise InvalidAnswer(f"expected a regular file at {path}")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise InvalidAnswer("source exceeds 8 KiB")
        record["source_sha256"] = sha256(data).hexdigest()
        result = verify(task, data.decode(), workspace)
        record["status"] = result.status
        if result.status != "verified":
            record["diagnostic"] = result.log
    except (InvalidAnswer, UnicodeDecodeError) as exc:
        record.update(status="invalid", diagnostic=str(exc))
    except (OSError, RuntimeError) as exc:
        record.update(status="error", diagnostic=str(exc))
    record["check_seconds"] = round(time.monotonic() - before, 3)
    return record


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="rattlebench", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="show available tasks")
    new = sub.add_parser("start", help="copy a task into a fresh working directory")
    new.add_argument("task", choices=catalog())
    new.add_argument("--out", type=Path, help="new directory, default attempts/TASK")
    one = sub.add_parser("verify", help="check one reviewed solution")
    one.add_argument("task", choices=catalog())
    one.add_argument("file", nargs="?", type=Path, help="default attempts/TASK/solution.rt")
    suite = sub.add_parser("score", help="check a directory of TASK/solution.rt entries")
    suite.add_argument("directory", nargs="?", type=Path, default=Path("attempts"))
    for command in (one, suite):
        command.add_argument("--json", action="store_true", help="emit a single JSON report")
    args = parser.parse_args(argv)
    if args.command == "list":
        for task in catalog():
            print(f"{task:14} {prompt(task).splitlines()[0].removeprefix('# ')}")
        return 0
    if args.command == "start":
        directory = args.out or Path("attempts") / args.task
        try:
            start(args.task, directory)
        except FileExistsError:
            parser.error(f"{directory} already exists. Use --out to choose a fresh directory.")
        except OSError as exc:
            parser.error(str(exc))
        print(f"Give your agent {directory}/instruction.md and {directory}/solution.rt")
        return 0

    workspace = Path(os.getenv("RATTLEBENCH_WORK", ROOT / ".rattlebench")).resolve()
    records = []
    if args.command == "verify":
        path = args.file or Path("attempts") / args.task / "solution.rt"
        records.append(evaluate(args.task, path, workspace))
    else:
        for task in catalog():
            path = args.directory / task / "solution.rt"
            if path.exists():
                records.append(evaluate(task, path, workspace))
            else:
                records.append({"task": task, "status": "missing"})

    count = sum(row["status"] == "verified" for row in records)
    report = {"schema": "rattlebench/1", "verified": count, "total": len(records), "results": records}
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        for row in records:
            print(f"{row['task']:14} {row['status']}")
            if "diagnostic" in row:
                print(row["diagnostic"], file=sys.stderr)
        print(f"{count}/{len(records)} verified")
    if any(row["status"] == "error" for row in records):
        return 2
    return 0 if count == len(records) else 1


if __name__ == "__main__":
    sys.exit(main())
