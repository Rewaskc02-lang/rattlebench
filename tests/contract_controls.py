"""Require green provider builds and independently test each downstream caller."""

from pathlib import Path

from rattlebench.engine import ROOT, TEMPLATES, build_target, put_once
from tracks.contracts.cases import CASES, consumer_source, provider_source
from hashlib import sha256


def stage(name: str, work: Path) -> tuple[str, str]:
    case = CASES[name]
    provider, client = provider_source(case), consumer_source(case)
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
            if result.status != want:
                failures.append(label)
                print(result.log, flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} unexpected contract check outcomes")
    print("8/8 providers verified, 4/4 compatible clients verified, 4/4 incompatible clients rejected")


if __name__ == "__main__":
    main()
