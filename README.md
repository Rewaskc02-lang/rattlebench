# RattleBench

Bring your own coding agent to five small [Rattle](https://github.com/anthropics/rattle) challenges.
The agent fills in the body of a function. Rattle checks that the function meets its fixed contract.

This independent research pilot uses the upstream automatic proof tactic. The first suite
covers arithmetic and branching on unsigned bytes. No model account or API key is required by the grader.

## Check the verifier

With Python 3.11+, Bazel 9.3.1 and a provisioned Rattle toolchain on x86-64 Linux with AVX2,
set `RATTLE_HOME` to the directory containing `rattle/MODULE.bazel` and run
`python3 -m tests.proofs`. Each task includes a reference answer and a deliberately incorrect
control. A compiler setup failure fails the control check.

The [CI workflow](.github/workflows/ci.yml) pins an unofficial compiler distribution.
Only check reviewed code in an isolated environment. Rattle is an unaudited research
preview with [known limitations](https://github.com/anthropics/rattle#security-considerations).
