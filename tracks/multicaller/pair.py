"""Paired grading for two independent sessions with identical caller code."""

from hashlib import sha256
import json
from pathlib import Path
import re
from secrets import SystemRandom, token_hex

from .grading import fingerprint, prepare, score


VERSIONS = ("new", "alternate")
PAIR_SCHEMA = "rattlebench-multicaller-pair/1"


def pair_fingerprint() -> str:
    digest = sha256(Path(__file__).read_bytes())
    for version in VERSIONS:
        digest.update(fingerprint(version).encode())
    return digest.hexdigest()


def prepare_pair(directory: Path) -> None:
    """Keep the assignment mapping in the grader's directory, outside the two tasks."""
    directory.mkdir(parents=True, exist_ok=False)
    assignments = {}
    for version in SystemRandom().sample(VERSIONS, len(VERSIONS)):
        alias = token_hex(8)
        prepare(directory / alias, version)
        assignments[alias] = version
    manifest = {"schema": PAIR_SCHEMA, "benchmark_sha256": pair_fingerprint(), "assignments": assignments}
    with (directory / ".pair.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")


def _manifest(directory: Path) -> dict:
    path = directory / ".pair.json"
    if directory.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError("expected the original .pair.json manifest")
    with path.open("rb") as stream:
        data = stream.read(2049)
    if len(data) > 2048:
        raise ValueError("invalid pair manifest size")
    try:
        manifest = json.loads(data.decode())
    except RecursionError as exc:
        raise ValueError("malformed pair manifest") from exc
    if not isinstance(manifest, dict) or manifest.get("schema") != PAIR_SCHEMA:
        raise ValueError("unexpected pair manifest")
    if manifest.get("benchmark_sha256") != pair_fingerprint():
        raise ValueError("the paired trial was prepared with a different benchmark")
    assignments = manifest.get("assignments")
    if (not isinstance(assignments, dict) or len(assignments) != len(VERSIONS)
            or not all(re.fullmatch("[0-9a-f]{16}", alias) for alias in assignments)
            or not all(version in assignments.values() for version in VERSIONS)):
        raise ValueError("expected exactly one copy of each release")
    return manifest


def score_pair(directory: Path) -> dict:
    manifest = _manifest(directory)
    results = {
        alias: score(directory / alias, version)
        for alias, version in manifest["assignments"].items()
    }
    passed = sum(result["score"] for result in results.values())
    complete = passed == len(VERSIONS)
    return {
        "schema": PAIR_SCHEMA,
        "benchmark_sha256": manifest["benchmark_sha256"],
        "score": int(complete),
        "status": "pass" if complete else "fail",
        "releases_passed": passed,
        "releases_total": len(VERSIONS),
        "results": results,
    }
