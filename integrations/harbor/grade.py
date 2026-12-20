"""Entry point for the separate verifier container. Keep imports outside /app."""

from pathlib import Path
import sys


def grade(candidate: Path, task: str, work: Path) -> int:
    from rattlebench.engine import InvalidAnswer, MAX_BYTES, verify

    if candidate.is_symlink() or not candidate.is_file():
        return 0
    with candidate.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        return 0
    try:
        result = verify(task, data.decode(), work)
    except (InvalidAnswer, UnicodeDecodeError) as exc:
        print(exc)
        return 0
    if result.status == "verified":
        return 1
    print(result.log)
    if result.status == "unproved":
        return 0
    raise RuntimeError("No proof verdict. Inspect the compiler log before regrading.")


def main() -> None:
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    task = (here / "task-id").read_text().strip()
    reward = grade(Path("/app/solution.rt"), task, Path("/grading"))
    output = Path("/logs/verifier/reward.txt")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as out:
        print(reward, file=out)


if __name__ == "__main__":
    main()
