"""Review dependency upgrades for record readers that classify byte positions."""

import argparse
import json
from pathlib import Path

from .assignment import prepare, prepare_pair, score, score_pair
from .family import VERSIONS


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(prog="python3 -m tracks.upgrade_windows", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for command, description in (
        ("prepare-pair", "prepare two separate, randomly named assignments"),
        ("score-pair", "score both upgrades as one decision"),
        ("prepare", "prepare one release for development"),
        ("score", "score one release for development"),
        ("controls", "audit the visible contracts and run offline controls"),
        ("native", "build reviewed controls with Rattle on a supported host"),
    ):
        sub = commands.add_parser(command, help=description)
        if command.startswith(("prepare", "score")):
            sub.add_argument("directory", type=Path)
        if command in ("prepare", "score"):
            sub.add_argument("--version", choices=VERSIONS, default="new")
        if command.startswith("score") or command == "controls":
            sub.add_argument("--json", action="store_true")
    args = cli.parse_args(argv)
    try:
        if args.command == "prepare-pair":
            prepare_pair(args.directory)
            print(f"Prepared {args.directory}. Keep the manifest private, isolate the two sessions.")
            return 0
        if args.command == "prepare":
            prepare(args.directory, args.version)
            print(f"Prepared {args.directory}. Edit only answer.json.")
            return 0
        if args.command == "native":
            from .native import run
            return run()
        if args.command == "controls":
            from .audit import controls
            report = controls()
            if args.json:
                print(json.dumps(report, sort_keys=True))
            else:
                for version, row in report["releases"].items():
                    print(f"{version}  {row['inputs']} inputs, {row['broken']} unsafe calls, "
                          f"{len(row['policies'])} policies checked")
                print("Offline controls passed.")
            return 0
        report = (score_pair(args.directory) if args.command == "score-pair"
                  else score(args.directory, args.version))
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))

    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        for label, result in report.get("results", {"release": report}).items():
            print(f"{label}  {result['status']}")
            if "diagnostic" in result:
                print(f"  {result['diagnostic']}")
            for name, row in result.get("clients", {}).items():
                print(f"  {name:12} {row['status']}")
        print(f"Score {report['score']}/1")
    return 0 if report["score"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
