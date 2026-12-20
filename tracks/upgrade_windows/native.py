"""Cross-crate Rattle controls. No participant input reaches the compiler."""

from pathlib import Path

from rattlebench.diagnostics import open_goals
from rattlebench.engine import ROOT, build_target
from tests.contract_controls import stage_sources

from .family import READERS, VERSIONS, client_source, provider_source, reference_answer


# The order within each tuple matches the reviewed guard ranges. Shrinking a
# single guard must reopen exactly its own obligation, including on mixed clients.
LOW = "returns-clause-rule1"
MIDDLE = "returns-clause-rule2"
# The pinned compiler names the precondition after the local binding.
# The negative guard at offset 251 puts the call in the final else branch.
INPUT = "seek-position-requires"
AFTER_GUARD = "seek-position-else-offset-le250-requires"
EXPECTED = {
    "new": {"captions": (LOW,), "samples": (LOW, MIDDLE), "timeline": (LOW, MIDDLE, INPUT)},
    "alternate": {"archive": (INPUT,), "samples": (LOW, MIDDLE), "timeline": (LOW, MIDDLE, INPUT)},
}


def cases():
    for name in READERS:
        yield "old", name, "unchanged", None, set()
    for version in VERSIONS:
        repairs = reference_answer(version)["repairs"]
        if repairs.keys() != EXPECTED[version].keys():
            raise RuntimeError(f"{version}: unexpected affected readers")
        for name in READERS:
            goals = EXPECTED[version].get(name, ())
            yield version, name, "unchanged", None, set(goals)
            if not goals:
                continue
            ranges = repairs[name]["ranges"]
            yield version, name, "repaired", ranges, set()
            for index, ((low, high), goal) in enumerate(zip(ranges, goals, strict=True)):
                # Expose exactly the last unsafe position in this interval.
                shorter = [[low, high - 1]] if low < high else []
                bad = ranges[:index] + shorter + ranges[index + 1:]
                if bad:  # A single one-byte range was already tested unchanged.
                    if goal == INPUT:
                        if high != 251 or name != "timeline":
                            raise RuntimeError("Review the generated precondition name for this branch")
                        goal = AFTER_GUARD
                    yield version, name, f"miss-{high}", bad, {goal}


def matches(status: str, goals: set[str], expected: set[str]) -> bool:
    if not expected:
        return status == "verified" and not goals
    return status == "unproved" and goals == expected



def run(work: Path = ROOT / ".rattlebench") -> int:
    failures = []
    checked = 0
    for version, name, variant, ranges, expected in cases():
        provider, caller = stage_sources(provider_source(version), client_source(name, ranges), work)
        for role, target, wanted in (("provider", provider, set()), ("caller", caller, expected)):
            label = f"{version}/{name}/{variant}/{role}"
            verdict = build_target(target, work)
            goals = {goal["name"] for goal in open_goals(verdict.log)}
            print(f"{label} {verdict.status} {sorted(goals)}", flush=True)
            checked += 1
            if not matches(verdict.status, goals, wanted):
                failures.append(label)
                print(f"Expected {sorted(wanted)}\n{verdict.log}", flush=True)
    if failures:
        raise RuntimeError(f"unexpected upgrade-window results: {failures}")
    print(f"Byte-window upgrade: {checked}/{checked} native controls passed")
    return 0
