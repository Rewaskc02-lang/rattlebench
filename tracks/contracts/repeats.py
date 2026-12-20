# SPDX-License-Identifier: Apache-2.0
"""Summarize repeated local contract-review trials without making model calls."""
import argparse
import json
from pathlib import Path

from .__main__ import score


def fraction(num, den):
    return {"passed": num, "total": den, "percent": round(100 * num / den, 4)}


def metrics(rounds):
    """Each round maps the same paired task names to strict booleans, in trial order."""
    if not rounds or not rounds[0]:
        raise ValueError("supply at least one nonempty round")
    names = sorted(rounds[0])
    for outcome in rounds:
        if sorted(outcome) != names:
            raise ValueError("inconsistent set of pairs")
        if any(type(x) is not bool for x in outcome.values()):
            raise ValueError("a completed pair needs an explicit boolean result")
    k, n = len(rounds), len(names)
    successes = {name: sum(r[name] for r in rounds) for name in names}
    result = {
        "rounds": k, "pairs": n,
        "first_round": fraction(sum(rounds[0].values()), n),
        "pass@1": fraction(sum(successes.values()), n * k),
        "successes_by_pair": successes,
    }
    if k > 1:
        result[f"pass@{k}"] = fraction(sum(w > 0 for w in successes.values()), n)
        result[f"pass^{k}"] = fraction(sum(w == k for w in successes.values()), n)
    return result


def summarize(paths):
    dirs = [Path(d) for d in paths]
    if not dirs or any(d.is_symlink() or not d.is_dir() for d in dirs):
        raise ValueError("each round needs a real answer directory")
    if len({(d.stat().st_dev, d.stat().st_ino) for d in dirs}) != len(dirs):
        raise ValueError("same directory used more than once")
    trials = [score(d) for d in dirs]
    if len({t["benchmark_sha256"] for t in trials}) != 1:
        raise ValueError("different benchmark revisions")
    checks = {t["assignment_check"] for t in trials}
    if checks != {"matched"}:
        raise ValueError("each round needs an original manifest. Prepare it with python3 -m tracks.contracts prepare")
    # No pooling of successful half-pairs across different attempts.
    result = metrics([r["pairs"] for r in trials])
    result["schema"] = "rattlebench-review-repeats/1"
    result["benchmark_sha256"] = trials[0]["benchmark_sha256"]
    result["assignment_check"] = trials[0]["assignment_check"]
    result["case_diagnostics"] = [
        {k: trial[k] for k in ("cases_passed", "cases_total", "missing", "invalid",
                               "false_clearances", "unnecessary_blocks")}
        for trial in trials]
    result["scope"] = "Self-reported development trials. Configuration and independence not authenticated."
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rounds", nargs="+", type=Path, help="chronological trial folders from one setup")
    args = p.parse_args(argv)
    try:
        report = summarize(args.rounds)
    except (ValueError, OSError, RecursionError) as e:
        p.error(str(e))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
