"""Run the positive and negative controls with the actual Rattle toolchain."""

from pathlib import Path
import sys

from rattlebench.engine import MARKER, ROOT, catalog, starter, verify


def main() -> int:
    failures = 0
    for task in catalog():
        for case, expected in (("good", "verified"), ("bad", "unproved")):
            body = (Path(__file__).parent / "cases" / task / f"{case}.rt").read_text()
            source = starter(task).replace(MARKER, "    " + body.strip())
            print(f"Checking {task}/{case}, expect {expected}", flush=True)
            result = verify(task, source, ROOT / ".rattlebench")
            if result.status != expected:
                print(f"Got {result.status}\n{result.log}", file=sys.stderr)
                failures += 1
            else:
                print(f"  OK ({expected})", flush=True)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
