"""Export the offline contract review track for Harbor, one session per item."""

import argparse
import json
from pathlib import Path
import shutil

from integrations.harbor.__main__ import write
from tracks.contracts import cases
from tracks.contracts.__main__ import assignment

IMAGE = "python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2"


def reference(case: cases.Case) -> dict:
    answer = {"decision": case.decision}
    if case.decision != "reuse":
        answer.update(zip(("x", "y", "result"), case.pair.witness))
    return answer


def export_review(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=False)
    for name, case in sorted(cases.CASES.items()):
        folder = destination / name
        folder.mkdir()
        for file in ("LICENSE", "NOTICE"):
            shutil.copyfile(Path(__file__).resolve().parents[2] / file, folder / file)
        write(folder / "task.toml", f'''schema_version = "1.4"
artifacts = ["/app/answer.json"]

[task]
name = "rattle-stack/review-{name}"

[metadata]
category = "programming"

[agent]
timeout_sec = 300.0

[environment]
workdir = "/app"
cpus = 1
memory_mb = 2048
storage_mb = 4096

[verifier]
environment_mode = "separate"
timeout_sec = 60.0

[verifier.environment]
network_mode = "no-network"
cpus = 1
memory_mb = 512
storage_mb = 2048
workdir = "/app"
''')
        for file, text in assignment(name).items():
            output = folder if file == "instruction.md" else folder / "environment"
            write(output / file, text)
        write(folder / "environment/Dockerfile", f"""FROM {IMAGE}
WORKDIR /app
COPY answer.json client.rt provider.txt /app/
""")
        answer = json.dumps(reference(case))
        write(folder / "solution/solve.sh",
              f"#!/bin/sh\nset -eu\nprintf '%s\\n' '{answer}' > /app/answer.json\n")
        tests = folder / "tests"
        write(tests / "Dockerfile", f"FROM {IMAGE}\nWORKDIR /app\nCOPY . /tests/\n")
        write(tests / "test.sh", "#!/bin/sh\nset -eu\nexec python3 -I /tests/grade.py\n")
        write(tests / "case-id", name + "\n")
        write(tests / "tracks/__init__.py", "")
        base = Path(cases.__file__).parent
        package = tests / "tracks/contracts"
        package.mkdir()
        for file in ("__init__.py", "__main__.py", "cases.py", "manifest.py"):
            shutil.copyfile(base / file, package / file)
        shutil.copyfile(Path(__file__).with_name("review_grade.py"), tests / "grade.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        export_review(args.destination)
    except OSError as exc:
        parser.error(str(exc))
    print(f"Exported {len(cases.CASES)} independent review items to {args.destination}")


if __name__ == "__main__":
    main()
