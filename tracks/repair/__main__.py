"""Run proof repair separately from the implementation benchmark."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

from rattlebench.__main__ import compiler_digest
from rattlebench.engine import ROOT, TEMPLATES, InvalidAnswer, Verdict, build_target, put_once


TRACK = Path(__file__).resolve().parent
TASKS = ("earliest",)
STARTER_FILES = ("instruction.md", "program.rt", "spec.antt", "goal.antt", "answer.antt")
LIMIT = 2048
TOKEN = re.compile(r"known\.if-first-second\.branch|[A-Za-z_][A-Za-z_0-9]*|[↦()\[\]|]|\s+")
TERMS = {"elim", "inl", "inr", "grind_qf", "grind", "omega", "refl",
         "known.if-first-second.branch", "↦", "(", ")", "[", "]", "|"}


def files_for(task: str) -> dict[str, str]:
    if task not in TASKS:
        raise ValueError("unknown repair task")
    return {name: (TRACK / task / name).read_text(encoding="utf-8") for name in STARTER_FILES}


def start(task: str, directory: Path) -> None:
    frozen = files_for(task)
    directory.mkdir(parents=True, exist_ok=False)
    for name, text in frozen.items():
        put_once(directory / name, text)


def expression(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise InvalidAnswer("expected a regular answer.antt file")
    with path.open("rb") as file:
        data = file.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise InvalidAnswer("answer exceeds 2 KiB")
    text = data.decode("utf-8").strip()
    # The checked-in reference carries source attribution outside the expression.
    header = (
        "-- SPDX-License-Identifier: Apache-2.0\n"
        "-- Copyright 2026 Anthropic PBC\n"
        "-- Adapted from the Rattle guide for an earlier-deadline exercise. See NOTICE.\n"
    )
    text = text.removeprefix(header)
    if not text:
        raise InvalidAnswer("provide one proof expression")
    tokens = TOKEN.findall(text)
    if "".join(tokens) != text:
        raise InvalidAnswer("only the proof expression may change")
    # The pilot needs case names only as binders. This is a deliberately small
    # tactic language, not a parser or a sandbox for arbitrary AnTT modules.
    forbidden = {"axiom", "pub", "from", "use", "mod", "import", "opaque", "def", "let"}
    binders = set(re.findall(r"\b(?:inl|inr)\s+([a-z][a-z0-9_]*)\s*↦", text)) - forbidden
    for token in tokens:
        if not token.isspace() and token not in TERMS and token not in binders:
            raise InvalidAnswer(f"unexpected token {token!r}")
    return text


def stage(task: str, answer: str, workspace: Path) -> str:
    frozen = files_for(task)
    wrapper = frozen["goal.antt"]
    if wrapper.count("?answer") != 1:
        raise RuntimeError("bad proof template")
    contents = {
        "src/lib.rt": frozen["program.rt"],
        "specs/Lib.antt": frozen["spec.antt"],
        "proofs/Lib.antt": wrapper.replace("?answer", answer.replace("\n", "\n        ")),
        "BUILD.bazel": (TEMPLATES / "BUILD.bazel").read_text(),
    }
    put_once(workspace / "MODULE.bazel", (TEMPLATES / "MODULE.bazel").read_text())
    digest = sha256(json.dumps(contents, sort_keys=True).encode()).hexdigest()
    package = f"repair/{digest}"
    for filename, text in contents.items():
        put_once(workspace / package / filename, text)
    return f"//{package}:submission"


def grade(task: str, path: Path, workspace: Path) -> Verdict:
    target = stage(task, expression(path), workspace)
    verdict = build_target(target, workspace)
    if verdict.status == "error" and proof_error(verdict.log):
        return Verdict("unproved", verdict.log)
    return verdict


def proof_error(log: str) -> bool:
    return bool(re.search(r"(?m)^error: .+\n\s*--> [^\n]*/proofs/Lib\.antt:\d+:\d+", log))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tracks.repair", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("start", help="create an isolated assignment")
    new.add_argument("task", choices=TASKS)
    new.add_argument("directory", type=Path)
    check = commands.add_parser("verify", help="check a reviewed proof expression")
    check.add_argument("task", choices=TASKS)
    check.add_argument("file", type=Path)
    check.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "start":
        try:
            start(args.task, args.directory)
        except OSError as exc:
            parser.error(str(exc))
        print(f"Repair {args.directory / 'answer.antt'}")
        return 0

    workspace = Path(os.getenv("RATTLEBENCH_WORK", ROOT / ".rattlebench")).resolve()
    try:
        result = grade(args.task, args.file, workspace)
    except (InvalidAnswer, UnicodeDecodeError) as exc:
        result = Verdict("invalid", str(exc))
    except (OSError, RuntimeError) as exc:
        result = Verdict("error", str(exc))

    report = {
        "schema": "rattlebench-repair/1",
        "task": args.task,
        "status": result.status,
        "compiler_sha256": compiler_digest(),
        "task_sha256": sha256(json.dumps(files_for(args.task), sort_keys=True).encode()).hexdigest(),
    }
    if result.status != "verified":
        report["diagnostic"] = result.log
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(f"Proof repair / {args.task}  {result.status}")
        if "diagnostic" in report:
            print(result.log, file=sys.stderr)
    if result.status == "error":
        return 2
    return 0 if result.status == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
