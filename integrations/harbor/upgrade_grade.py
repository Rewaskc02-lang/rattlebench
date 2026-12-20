"""Grade one captured answer with the trusted model for this release."""

from hashlib import sha256
from pathlib import Path
import stat
import sys
from types import ModuleType


def grade(path: Path, grading: ModuleType, version: str) -> dict:
    """Read a static artifact as bounded data. Let grader errors propagate."""
    if version not in ("new", "alternate"):
        raise ValueError("unexpected verifier release")
    invalid = {"status": "invalid", "score": 0}
    if path.parent.is_symlink():
        return invalid
    try:
        info = path.lstat()
    except FileNotFoundError:
        return dict(invalid, diagnostic="missing answer.json")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        return dict(invalid, diagnostic="expected a regular, unlinked answer.json")
    with path.open("rb") as stream:
        raw = stream.read(grading.ANSWER_LIMIT + 1)
    if len(raw) > grading.ANSWER_LIMIT:
        return dict(invalid, diagnostic="oversized answer.json")
    identity = {"answer_sha256": sha256(raw).hexdigest()}
    try:
        repairs = grading.decode(raw)
    except (ValueError, RecursionError) as exc:
        return identity | invalid | {"diagnostic": str(exc)}
    return identity | grading.evaluate(repairs, version)


def main() -> None:
    directory = Path(__file__).resolve().parent
    sys.path.insert(0, str(directory))
    from upgrade_model import grading

    version = (directory / "release").read_text(encoding="ascii").strip()
    result = grade(Path("/app/answer.json"), grading, version)
    with Path("/logs/verifier/reward.txt").open("x", encoding="ascii") as reward:
        print(result["score"], file=reward)


if __name__ == "__main__":
    main()
