"""Create isolated sessions and score collected answers from a trusted checkout."""

from hashlib import sha256
import json
from pathlib import Path
import re
from secrets import SystemRandom, token_hex
import stat

from .family import READERS, RELEASES, VERSIONS, client_source
from .grading import ANSWER_LIMIT, decode, evaluate, strict_json


SCHEMA = "rattlebench-upgrade-windows/1"
PAIR_SCHEMA = "rattlebench-upgrade-windows-pair/1"
MANIFEST = ".pair.json"


def assignment(version: str) -> dict[str, str]:
    if version not in VERSIONS:
        raise ValueError("expected one of the two proposed releases")
    return {
        "instruction.md": Path(__file__).with_name("instruction.md").read_text(encoding="utf-8"),
        "provider-old.txt": RELEASES["old"].contract() + ";\n",
        "provider-new.txt": RELEASES[version].contract() + ";\n",
        **{f"clients/{name}.rt": client_source(name) for name in READERS},
        "answer.json": '{"repairs": {}}\n',
    }


def fingerprint(version: str | None = None) -> str:
    digest = sha256()
    for filename in ("assignment.py", "family.py", "grading.py"):
        digest.update(Path(__file__).with_name(filename).read_bytes())
    for release in (VERSIONS if version is None else (version,)):
        digest.update(json.dumps(assignment(release), sort_keys=True).encode())
    return digest.hexdigest()


def prepare(directory: Path, version: str = "new") -> None:
    files = assignment(version)
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "clients").mkdir()
    for filename, contents in files.items():
        with (directory / filename).open("xb") as stream:
            stream.write(contents.encode())


def prepare_pair(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=False)
    assignments = {}
    for version in SystemRandom().sample(VERSIONS, len(VERSIONS)):
        alias = token_hex(8)
        prepare(directory / alias, version)
        assignments[alias] = version
    data = {"schema": PAIR_SCHEMA, "benchmark_sha256": fingerprint(), "assignments": assignments}
    with (directory / MANIFEST).open("x", encoding="utf-8") as out:
        json.dump(data, out, sort_keys=True, indent=2)
        out.write("\n")


def _contents(directory: Path) -> set[str]:
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError(f"expected an ordinary directory: {directory.name}")
    return {path.name for path in directory.iterdir()}


def _read(path: Path, limit: int) -> bytes:
    # Score a static copy. Check before opening so links and FIFOs are never read.
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"expected a regular, unlinked file: {path.name}")
    with path.open("rb") as stream:
        return stream.read(limit + 1)


def check_assignment(directory: Path, version: str) -> None:
    files = assignment(version)
    top = {name.split("/")[0] for name in files}
    if _contents(directory) - {"answer.json"} != top - {"answer.json"}:
        raise ValueError("unexpected or missing assignment files")
    if _contents(directory / "clients") != {f"{name}.rt" for name in READERS}:
        raise ValueError("unexpected or missing client files")
    for filename, text in files.items():
        if filename != "answer.json":
            expected = text.encode()
            if _read(directory / filename, len(expected)) != expected:
                raise ValueError(f"frozen assignment file changed: {filename}")


def score(directory: Path, version: str = "new") -> dict:
    check_assignment(directory, version)
    report = {"schema": SCHEMA, "benchmark_sha256": fingerprint(version)}
    try:
        raw = _read(directory / "answer.json", ANSWER_LIMIT)
        if len(raw) <= ANSWER_LIMIT:
            report["answer_sha256"] = sha256(raw).hexdigest()
        repairs = decode(raw)
    except FileNotFoundError:
        return dict(report, status="invalid", score=0, diagnostic="missing answer.json")
    except ValueError as exc:
        return dict(report, status="invalid", score=0, diagnostic=str(exc))
    return report | evaluate(repairs, version)


def _manifest(directory: Path) -> dict:
    entries = _contents(directory)
    if MANIFEST not in entries:
        raise ValueError("missing pair manifest")
    raw = _read(directory / MANIFEST, 2048)
    if len(raw) > 2048:
        raise ValueError("oversized pair manifest")
    data = strict_json(raw)
    if (not isinstance(data, dict) or data.keys() != {"schema", "benchmark_sha256", "assignments"}
            or data["schema"] != PAIR_SCHEMA or data["benchmark_sha256"] != fingerprint()):
        raise ValueError("pair manifest does not match this benchmark")
    mapping = data["assignments"]
    if (not isinstance(mapping, dict) or len(mapping) != len(VERSIONS)
            or not all(re.fullmatch("[0-9a-f]{16}", alias) for alias in mapping)
            or not all(version in mapping.values() for version in VERSIONS)
            or entries != set(mapping) | {MANIFEST}):
        raise ValueError("expected exactly one folder per release")
    return data


def score_pair(directory: Path) -> dict:
    data = _manifest(directory)
    results = {alias: score(directory / alias, version)
               for alias, version in data["assignments"].items()}
    passed = sum(result["score"] for result in results.values())
    complete = passed == len(VERSIONS)
    return {
        "schema": PAIR_SCHEMA,
        "benchmark_sha256": data["benchmark_sha256"],
        "status": "pass" if complete else "fail",
        "score": int(complete),
        "releases_passed": passed,
        "releases_total": len(VERSIONS),
        "results": results,
    }
