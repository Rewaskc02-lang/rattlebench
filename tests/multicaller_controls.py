"""Exercise two upgrades and their repairs using native Rattle builds."""

from pathlib import Path

from rattlebench.diagnostics import open_goals
from rattlebench.engine import ROOT, build_target
from tests.contract_controls import stage_sources
from tracks.multicaller.family import CLIENTS, client_source, provider_source, reference_answer


def cases():
    # Independent expectations. A library upgrade may break an input requirement
    # or an output guarantee, while leaving other callers provable.
    for name in sorted(CLIENTS):
        yield "old", name, None, None
    changes = {
        "new": {"bulk": "reserve-requires", "receipt": "returns-clause-rule1"},
        "alternate": {"preview": "returns-clause-rule1", "receipt": "returns-clause-rule1"},
    }
    for version, affected in changes.items():
        fixes = reference_answer(version)["repairs"]
        if set(fixes) != set(affected):
            raise AssertionError(f"unexpected repair set for {version}")
        for name in sorted(CLIENTS):
            yield version, name, None, affected.get(name)
            if name in affected:
                threshold = fixes[name]["threshold"]
                yield version, name, threshold, None
                yield version, name, threshold + 1, affected[name]


def stage(work: Path):
    for version, name, threshold, expected in cases():
        labels = stage_sources(provider_source(version), client_source(name, threshold), work)
        label = f"{version}/{name}/{threshold if threshold is not None else 'unchanged'}"
        yield label, labels, expected


def main():
    checked = 0
    failed = []
    for name, (provider, client), goal in stage(ROOT / ".rattlebench"):
        for component, target, expected in (("provider", provider, None), ("client", client, goal)):
            verdict = build_target(target, ROOT / ".rattlebench")
            goals = {item["name"] for item in open_goals(verdict.log)}
            valid = ((verdict.status == "verified" and not goals) if expected is None else
                     (verdict.status == "unproved" and goals == {expected}))
            print(f"{name}/{component} {verdict.status} {sorted(goals)}", flush=True)
            if not valid:
                failed.append(f"{name}/{component}")
                print(verdict.log, flush=True)
            checked += 1
    if failed:
        raise SystemExit(f"Unexpected multi-caller outcomes: {failed}")
    print(f"Multi-caller repair: {checked}/{checked} build controls passed")


if __name__ == "__main__":
    main()
