"""Require green provider builds and independently test each downstream caller."""

from pathlib import Path

from rattlebench.diagnostics import open_goals
from rattlebench.engine import ROOT, TEMPLATES, build_target, put_once
from tracks.contracts.cases import CASES, consumer_source, provider_source
from hashlib import sha256


def stage(name: str, work: Path) -> tuple[str, str]:
    case = CASES[name]
    provider, client = provider_source(case), consumer_source(case)
    return stage_sources(provider, client, work)


def stage_sources(provider: str, client: str, work: Path) -> tuple[str, str]:
    """Compile two reviewed crates through their public interfaces."""
    digest = sha256((provider + "\0" + client).encode()).hexdigest()
    package = f"contracts/{digest}"
    rule = 'load("@rattle//bazel:rules.bzl", "rattle_library")\n\n'
    library = "rattle_library(name = \"provider\", visibility = [\"//visibility:public\"])\n"
    consumer = f'rattle_library(name = "client", deps = ["//{package}/provider:provider"])\n'
    put_once(work / "MODULE.bazel", (TEMPLATES / "MODULE.bazel").read_text())
    for crate, build, code in (("provider", library, provider), ("client", consumer, client)):
        directory = work / package / crate
        put_once(directory / "BUILD.bazel", rule + build)
        put_once(directory / "src/lib.rt", code)
        put_once(directory / "proofs/Lib.antt", (TEMPLATES / "Lib.antt").read_text())
    return f"//{package}/provider:provider", f"//{package}/client:client"


def main():
    work = ROOT / ".rattlebench"
    failures = []
    for name, case in sorted(CASES.items()):
        library, consumer = stage(name, work)
        expected = "verified" if case.decision == "reuse" else "unproved"
        for label, want in ((library, "verified"), (consumer, expected)):
            result = build_target(label, work)
            print(f"{name}/{label.split(':')[-1]} expected {want}, got {result.status}", flush=True)
            correct_goal = True
            if want == "unproved":
                obligation = (case.pair.name + "-requires"
                              if case.decision == "input_gap" else "returns-clause-rule1")
                names = {goal["name"] for goal in open_goals(result.log)}
                correct_goal = names == {obligation}
                print(f"  expected {obligation}, found {sorted(names)}", flush=True)
            if result.status != want or not correct_goal:
                failures.append(label)
                print(result.log, flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} unexpected contract check outcomes")
    safe = sum(case.decision == "reuse" for case in CASES.values())
    print(f"{len(CASES)} providers verified, {safe} compatible clients verified, "
          f"{len(CASES) - safe} incompatible clients rejected on their intended goals")


if __name__ == "__main__":
    main()
