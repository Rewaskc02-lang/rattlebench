"""Isolated verifier. Only the JSON artifact is read from the agent workspace."""

from pathlib import Path
import sys


def main():
    directory = Path(__file__).resolve().parent
    sys.path.insert(0, str(directory))
    from tracks.contracts.__main__ import correct, read_answer

    case = (directory / "case-id").read_text().strip()
    try:
        answer = read_answer(Path("/app/answer.json"))
    except (ValueError, RecursionError):
        reward = 0
    else:
        reward = int(correct(case, answer))
    with Path("/logs/verifier/reward.txt").open("x") as destination:
        print(reward, file=destination)


if __name__ == "__main__":
    main()
