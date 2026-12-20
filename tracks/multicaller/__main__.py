"""Identify all affected callers and repair exactly the calls that lose a guarantee."""

import argparse
import json
from pathlib import Path
import sys

from .grading import prepare, score


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(prog="python3 -m tracks.multicaller", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    new = commands.add_parser("prepare", help="create a new, isolated assignment")
    new.add_argument("directory", type=Path)
    grade = commands.add_parser("score", help="grade the proposal locally without running submitted code")
    grade.add_argument("directory", type=Path)
    grade.add_argument("--json", action="store_true", help="print a single JSON result")
    args = cli.parse_args(argv)
    try:
        if args.command == "prepare":
            prepare(args.directory)
            print(f"Prepared {args.directory}. Read instruction.md and edit only answer.json.")
            return 0
        report = score(args.directory)
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))
    if args.json:
        print(json.dumps(report))
    else:
        for name, row in report.get("clients", {}).items():
            print(f"{name:12} {row['status']}")
        if "diagnostic" in report:
            print(report["diagnostic"], file=sys.stderr)
        print(f"Frame reservation: {report['status']} ({report['score']}/1)")
    return 0 if report["score"] else 1


if __name__ == "__main__":
    sys.exit(main())
