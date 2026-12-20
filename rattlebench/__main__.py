"""Local RattleBench CLI. No service, model credentials or upload step."""

import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import sys
import time

from .comparison import compare, display
from .diagnostics import open_goals
from .engine import InvalidAnswer, MAX_BYTES, ROOT, SUITES, TASKS, TEMPLATES, catalog, starter, verify
from .environment import checks


def prompt(task: str) -> str:
    instructions = (TASKS / task / "instruction.md").read_text(encoding="utf-8")
    return instructions + """
Edit only the body of the function in solution.rt. Replace // TODO with
Rattle code. Use unsigned integers (u8/u16/u32), decimal literals,
arithmetic (+, -, *, /, %), comparisons, parentheses, tuples, as casts and
if/else blocks. You may bind intermediate values with let using lowercase
names. Use // for comments. Do not add imports, loops, helper functions
or manual tactics. The verifier supplies the automatic proof tactic.
Keep every contract, the signature and the outer braces exactly as provided.
Do not consult the reference solutions or modify the verifier.
"""


def start(task: str, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "instruction.md").write_text(prompt(task), encoding="utf-8")
    (directory / "solution.rt").write_text(starter(task), encoding="utf-8")


def prepare(directory: Path, suite: str | None) -> None:
    """Do not place controls or runner code in the agent's workspace."""
    directory.mkdir(parents=True, exist_ok=False)
    for task in catalog(suite):
        start(task, directory / task)


def evaluate(task: str, path: Path, workspace: Path, verbose: bool = False) -> dict:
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
        if result.status == "unproved":
            record["goals"] = open_goals(result.log)
        if verbose or (result.status != "verified" and not record.get("goals")):
            record["diagnostic"] = result.log
    except (InvalidAnswer, UnicodeDecodeError) as exc:
        record.update(status="invalid", diagnostic=str(exc))
    except (OSError, RuntimeError) as exc:
        record.update(status="error", diagnostic=str(exc))
    record["check_seconds"] = round(time.monotonic() - before, 3)
    return record


def compiler_digest() -> str | None:
    home = os.getenv("RATTLE_HOME")
    if home:
        try:
            with (Path(home) / "rattle/build/rattle").open("rb") as binary:
                return file_digest(binary, "sha256").hexdigest()
        except OSError:
            pass
    return None


def benchmark_digest() -> str:
    digest = sha256()
    for directory in (TASKS, TEMPLATES, ROOT / "rattlebench"):
        for path in sorted(directory.rglob("*")):
            if path.suffix in {".py", ".toml", ".rt", ".md", ".bazel", ".antt"}:
                digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
                digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def summarize(records: list[dict]) -> dict:
    breakdown = {}
    for suite, names in SUITES.items():
        selected = [row for row in records if row["task"] in names]
        if selected:
            breakdown[suite] = {
                "total": len(selected),
                "verified": sum(row["status"] == "verified" for row in selected),
            }
    return {
        "schema": "rattlebench/1",
        "benchmark_sha256": benchmark_digest(),
        "compiler_sha256": compiler_digest(),
        "verified": sum(row["status"] == "verified" for row in records),
        "total": len(records),
        "suites": breakdown,
        "results": records,
    }


def print_report(report: dict) -> None:
    for row in report["results"]:
        print(f"{row['task']:16} {row['status']}")
        for goal in row.get("goals", []):
            print(f"  line {goal['line']}  {goal['name']}  {goal['statement']}")
            if goal["reported_arguments"]:
                args = ", ".join(f"{k}={v}" for k, v in goal["reported_arguments"].items())
                print(f"  prover reported {args}")
        if "diagnostic" in row:
            print(row["diagnostic"], file=sys.stderr)
    if len(report["suites"]) > 1:
        for name, stats in report["suites"].items():
            print(f"{name:16} {stats['verified']}/{stats['total']}")
    print(f"{report['verified']}/{report['total']} verified")


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="rattlebench", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    pair = sub.add_parser("compare", help="compare two reports from matching environments")
    pair.add_argument("left", type=Path)
    pair.add_argument("right", type=Path)
    pair.add_argument("--json", action="store_true")
    listing = sub.add_parser("list", help="show available tasks")
    sub.add_parser("doctor", help="check host requirements without running a proof")
    new = sub.add_parser("start", help="copy a task into a fresh working directory")
    new.add_argument("task", choices=catalog())
    new.add_argument("--out", type=Path, help="new directory, default attempts/TASK")
    batch = sub.add_parser("prepare", help="prepare task folders in a new directory")
    batch.add_argument("directory", type=Path)
    one = sub.add_parser("verify", help="check one reviewed solution")
    one.add_argument("task", choices=catalog())
    one.add_argument("file", nargs="?", type=Path, help="default attempts/TASK/solution.rt")
    suite = sub.add_parser("score", help="check a directory of TASK/solution.rt entries")
    suite.add_argument("directory", nargs="?", type=Path, default=Path("attempts"))
    for command in (listing, batch, suite):
        command.add_argument("--suite", choices=SUITES, help="default: all suites")
    for command in (one, suite):
        command.add_argument("--json", action="store_true", help="emit a single JSON report")
        command.add_argument("--verbose", action="store_true", help="include the full build log")
    return parser, parser.parse_args(argv)


def main(argv=None) -> int:
    parser, args = parse_args(argv)
    if args.command == "compare":
        try:
            report = compare(args.left, args.right)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        if args.json:
            print(json.dumps(report, ensure_ascii=False))
        else:
            display(report)
        return 0
    if args.command == "doctor":
        results = checks()
        for ok, message in results:
            print(f"{'OK' if ok else 'MISSING':8} {message}")
        return 0 if all(ok for ok, _ in results) else 2
    if args.command == "list":
        for name, tasks in SUITES.items():
            if args.suite and args.suite != name:
                continue
            print(name.upper())
            for task in tasks:
                title = prompt(task).splitlines()[0].removeprefix("# ")
                print(f"  {task:16} {title}")
        return 0
    if args.command in ("start", "prepare"):
        try:
            if args.command == "start":
                directory = args.out or Path("attempts") / args.task
                start(args.task, directory)
                print(f"Give your agent {directory}/instruction.md and {directory}/solution.rt")
            else:
                directory = args.directory
                prepare(directory, args.suite)
                print(f"Prepared {len(catalog(args.suite))} tasks in {directory}")
        except FileExistsError:
            parser.error(f"{directory} already exists. Choose a fresh directory.")
        except OSError as exc:
            parser.error(str(exc))
        return 0

    workspace = Path(os.getenv("RATTLEBENCH_WORK", ROOT / ".rattlebench")).resolve()
    records = []
    if args.command == "verify":
        path = args.file or Path("attempts") / args.task / "solution.rt"
        records.append(evaluate(args.task, path, workspace, args.verbose))
    else:
        for task in catalog(args.suite):
            path = args.directory / task / "solution.rt"
            if path.exists() or path.is_symlink():
                records.append(evaluate(task, path, workspace, args.verbose))
            else:
                records.append({"task": task, "status": "missing"})

    report = summarize(records)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print_report(report)
    if any(row["status"] == "error" for row in records):
        return 2
    return 0 if report["verified"] == report["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
