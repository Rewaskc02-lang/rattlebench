"""CI checks for the separate proof repair track."""

from rattlebench.engine import ROOT
from tracks.repair.__main__ import TRACK, grade


def main() -> None:
    cases = [
        (ROOT / "tests/repair/earliest.antt", "verified"),
        (TRACK / "earliest/answer.antt", "unproved"),
    ]
    for path, expected in cases:
        result = grade("earliest", path, ROOT / ".rattlebench")
        print(f"{path.relative_to(ROOT)}: {result.status}", flush=True)
        if result.status != expected:
            raise RuntimeError(result.log)
        if expected == "unproved" and "earliest-ensures-as-written" not in result.log:
            raise RuntimeError("Expected the return proof to fail at its type: " + result.log)


if __name__ == "__main__":
    main()
