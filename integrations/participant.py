"""Produce a deterministic, reference-free participant kit from a clean checkout."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from rattlebench.engine import ROOT as BENCH
from rattlebench.__main__ import benchmark_digest, prompt
from rattlebench.engine import SUITES, catalog, starter
from tracks.contracts.__main__ import assignment
from tracks.contracts.cases import CASES
from tracks.repair.__main__ import TASKS, files_for
from tracks.multicaller.grading import assignment as upgrade_assignment
from tracks.upgrade_windows.assignment import assignment as windows_assignment


def revision() -> str:
    """Record a Git checkout only when its tracked files are clean."""
    try:
        root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"],
                                       cwd=BENCH, stderr=subprocess.DEVNULL, text=True).strip()
        if Path(root).resolve() != BENCH.resolve():
            return "unversioned"
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=BENCH).strip()
        if subprocess.check_output(["git", "status", "--porcelain"], cwd=BENCH).strip():
            return "uncommitted"
        return head
    except (OSError, subprocess.CalledProcessError):
        return "unversioned"


def payloads(revision: str) -> dict[str, bytes]:
    files = {}
    for name in catalog():
        files[f"implementation/{name}/instruction.md"] = prompt(name).encode()
        files[f"implementation/{name}/solution.rt"] = starter(name).encode()
    for name in TASKS:
        for file, text in files_for(name).items():
            files[f"repair/{name}/{file}"] = text.encode()
    for name in sorted(CASES):
        for file, text in assignment(name).items():
            files[f"review/{name}/{file}"] = text.encode()
    for file, text in upgrade_assignment().items():
        files[f"multicaller/frame-reservation/{file}"] = text.encode()
    for file, text in windows_assignment("new").items():
        files[f"windows/byte-windows/{file}"] = text.encode()
    for name in ("LICENSE", "NOTICE"):
        files[name] = (BENCH / name).read_bytes()
    manifest = {
        "schema": "rattlebench-participant-kit/2",
        "revision": revision,
        "benchmark_sha256": benchmark_digest(),
        "implementation": SUITES,
        "repair": list(TASKS),
        "review": sorted(CASES),
        "multicaller": ["frame-reservation"],
        "windows": ["byte-windows"],
        "original_files_sha256": {key: sha256(value).hexdigest() for key, value in files.items()},
    }
    files["manifest.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    files["README.md"] = f"""# RattleBench participant kit

This pack contains {len(catalog())} implementation assignments, {len(TASKS)} separate proof-repair assignment, {len(CASES)} contract review cases, one four-client repair and one five-reader repair. No model account information, grader, reference solutions or test controls are included.

## Run one task

1. Keep an untouched copy of the kit. Start a fresh workspace for each agent.
2. Pick one folder such as implementation/distance and give the agent only that folder.
3. Use the same prompt and budget for every participant. For example:

> Read instruction.md. Follow its constraints and edit only the requested answer file. Work within this folder and do not search for benchmark solutions.

4. Review changes before grading. Implementation tasks accept solution.rt. Proof-repair tasks accept answer.antt. Contract review and both dependency upgrades accept answer.json. Collect only those files.

## For the evaluator

Use the corresponding trusted RattleBench checkout. Its revision label is {revision}. If that is unversioned or uncommitted, keep the exact matching grader separately. Contract review and both upgrade exercises only need Python 3.11+. The implementation and repair graders require Rattle on x86-64 Linux with AVX2. The kit contains no executable verifier. If this unzipped folder is next to the checkout, run these commands from the checkout:

    python3 -m tracks.contracts score ../participant-kit/review --json
    python3 -m tracks.multicaller score ../participant-kit/multicaller/frame-reservation --json
    python3 -m tracks.upgrade_windows score ../participant-kit/windows/byte-windows --json
    python3 -m rattlebench doctor
    python3 -m rattlebench verify distance ../participant-kit/implementation/distance/solution.rt
    python3 -m rattlebench score ../participant-kit/implementation --json
    python3 -m tracks.repair verify earliest ../participant-kit/repair/earliest/answer.antt --json

Use a separate output for every report. Report each track separately. For blinded, matched releases, use the grader checkout to prepare fresh pairs. Missing implementation answers stay in the denominator. Count only reviewed runs without grading errors.

The manifest identifies the exact starting files. Answer hashes will change after editing. It does not authenticate agent identity. Only run reviewed code in an isolated environment. This kit is for research. The projects have no affiliation with Anthropic. The kit includes its Apache-2.0 LICENSE and NOTICE files.
""".encode()
    return files


def write(path: Path) -> None:
    files = payloads(revision())
    with ZipFile(path, "x") as archive:
        for filename, content in sorted(files.items()):
            info = ZipInfo("participant-kit/" + filename)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(files):
            raise ValueError("incomplete or corrupt archive")
        for filename, content in files.items():
            if archive.read("participant-kit/" + filename) != content:
                raise ValueError(f"starter mismatch: {filename}")
    print(path, len(files), "files", sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new .zip filename")
    try:
        write(parser.parse_args().destination)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
