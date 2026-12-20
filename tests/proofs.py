"""Run both controls per task with Rattle, recording actual outcomes in CI."""

import os
from pathlib import Path
import sys

from rattlebench.__main__ import benchmark_digest, compiler_digest
from rattlebench.diagnostics import open_goals
from rattlebench.engine import MARKER, ROOT, SUITES, starter, verify


def control(task: str, case: str, expected: str) -> tuple[bool, str]:
    body = (Path(__file__).parent / "cases" / task / f"{case}.rt").read_text()
    source = starter(task).replace(MARKER, "    " + body.strip())
    print(f"Checking {task}/{case}, expect {expected}", flush=True)
    result = verify(task, source, ROOT / ".rattlebench")
    goals = open_goals(result.log) if result.status == "unproved" else []
    if result.status != expected or (expected == "unproved" and not goals):
        print(f"Unexpected verdict or missing proof diagnostic: {result.status}\n{result.log}",
              file=sys.stderr, flush=True)
        return False, f"FAIL ({result.status})"
    print(f"  OK ({expected})", flush=True)
    return True, f"Open goals: {len(goals)}" if goals else "Verified"


def main() -> int:
    failures = 0
    rows = []
    for suite, tasks in SUITES.items():
        for task in tasks:
            accepted, reference = control(task, "good", "verified")
            rejected, negative = control(task, "bad", "unproved")
            failures += int(not accepted) + int(not rejected)
            rows.append(f"| {suite} | {task} | {reference} | {negative} |")

    count = len(rows) * 2
    summary = [
        f"## RattleBench · {count - failures}/{count} controls passed",
        "",
        "Each reference must verify. Each wrong answer must produce an open proof goal.",
        "",
        "| Suite | Task | Reference | Wrong answer |",
        "| --- | --- | --- | --- |",
        *rows,
        "",
        f"Benchmark SHA-256: {benchmark_digest()}",
        "",
        f"Compiler SHA-256: {compiler_digest()}",
    ]
    print("\n".join(summary))
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(path).open("a", encoding="utf-8") as log:
            print("\n".join(summary), file=log)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
