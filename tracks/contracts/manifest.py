"""Bind local assignments to a benchmark revision. No authorship or attestation claims."""

from hashlib import file_digest, sha256
import json
from pathlib import Path


def _expected(cases: dict[str, dict[str, str]], fingerprint: str) -> dict:
    return {
        "schema": "rattlebench-contract-trial/1",
        "benchmark_sha256": fingerprint,
        "files": {
            f"{name}/{filename}": sha256(text.encode("utf-8")).hexdigest()
            for name, files in cases.items()
            for filename, text in files.items()
            if filename != "answer.json"
        },
    }


def write_manifest(directory: Path, cases: dict[str, dict[str, str]], fingerprint: str) -> None:
    """Create the grader's manifest once, using the trusted assignment templates."""
    if directory.is_symlink():
        raise ValueError("trial directory cannot be a symlink")
    with (directory / ".trial.json").open("x", encoding="utf-8") as out:
        json.dump(_expected(cases, fingerprint), out, indent=2, sort_keys=True)
        out.write("\n")


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate manifest field")
    return fields


def validate_manifest(directory: Path, cases: dict[str, dict[str, str]], fingerprint: str) -> bool:
    """Return False for unbound imports. Reject any inconsistent bound assignment."""
    path = directory / ".trial.json"
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("trial directory and manifest must not be symlinks")
    if not path.exists():
        return False
    if not path.is_file():
        raise ValueError("expected .trial.json to be a regular file")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
    except (OSError, ValueError, RecursionError) as exc:
        raise ValueError("cannot read .trial.json as a valid manifest") from exc

    expected = _expected(cases, fingerprint)
    if manifest != expected:
        raise ValueError("trial manifest does not match this benchmark and its assignments")

    # Only visit paths from the grader, never paths supplied by the manifest.
    for name, files in cases.items():
        folder = directory / name
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError(f"expected a real case directory: {name}")
        for filename in files:
            source = folder / filename
            key = f"{name}/{filename}"
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"expected a regular file: {key}")
            if filename == "answer.json":
                continue
            try:
                with source.open("rb") as stream:
                    digest = file_digest(stream, "sha256").hexdigest()
            except OSError as exc:
                raise ValueError(f"cannot read assignment: {key}") from exc
            if digest != expected["files"][key]:
                raise ValueError(f"assignment changed: {key}")
    return True
