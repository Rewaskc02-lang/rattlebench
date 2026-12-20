"""Identify all affected callers and repair exactly the calls that lose a guarantee."""

import argparse
import json
from pathlib import Path
import sys

from .grading import prepare, score
from .pair import prepare_pair, score_pair


def _print_release(report: dict) -> None:
    for name, row in report.get("clients", {}).items():
        print(f"{name:12} {row['status']}")
    if "diagnostic" in report:
        print(report["diagnostic"], file=sys.stderr)


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(prog="python3 -m tracks.multicaller", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("prepare", "create a new, isolated assignment"),
        ("prepare-pair", "create two blinded assignment folders for independent sessions"),
        ("score", "grade a single assignment locally without executing submitted code"),
        ("score-pair", "grade both assignments as one release pair"),
    ):
        parser = commands.add_parser(command, help=help_text)
        parser.add_argument("directory", type=Path)
        if command.startswith("score"):
            parser.add_argument("--json", action="store_true", help="print a single JSON result")
    args = cli.parse_args(argv)
    try:
        if args.command == "prepare":
            prepare(args.directory)
            print(f"Prepared {args.directory}. Read instruction.md and edit only answer.json.")
            return 0
        if args.command == "prepare-pair":
            prepare_pair(args.directory)
            print(f"Prepared {args.directory}. Give each subfolder to a separate session. "
                  "Keep the parent folder with the grader.")
            return 0
        report = score_pair(args.directory) if args.command == "score-pair" else score(args.directory)
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    elif args.command == "score-pair":
        for alias, result in report["results"].items():
            print(f"{alias}  {result['status']}")
            _print_release(result)
        print(f"Releases passed: {report['releases_passed']}/{report['releases_total']}")
        print(f"Pair score: {report['score']}/1")
    else:
        _print_release(report)
        print(f"Frame reservation: {report['status']} ({report['score']}/1)")
    return 0 if report["score"] else 1


if __name__ == "__main__":
    sys.exit(main())
