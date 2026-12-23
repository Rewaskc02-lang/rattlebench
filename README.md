<a href="https://github.com/rattle-stack"><img src=".github/brand/banner.png" width="100%" alt="RattleBench · Test coding agents against Rattle contracts"></a>

[**Live Kaggle leaderboard**](https://www.kaggle.com/benchmarks/devpratapsingh05/rattlebench-upgrade-review) · [Run a local task](#give-an-agent-a-clean-assignment) · [Scoring guide](docs/results.md) · [Contribute](CONTRIBUTING.md)

# RattleBench

[![Proof controls and runner tests](https://github.com/rattle-stack/rattlebench/actions/workflows/ci.yml/badge.svg)](https://github.com/rattle-stack/rattlebench/actions/workflows/ci.yml)

A library update passes its own checks but can still break an app that uses it. Can an agent find the affected callers and fix exactly those calls?

| Try it | What gets checked |
| --- | --- |
| [Upgrade Review on Kaggle](docs/kaggle.md) | Six public tasks. Each needs correct answers for both versions of a library. |
| [Local coding challenges](#try-one-implementation-task) | 25 function bodies checked by [Rattle](https://github.com/anthropics/rattle) and AnTT with a fixed proof tactic. |
| [Proof repair](tracks/repair/) | A separate exercise with a fixed program and an editable handwritten proof. |
| [Audit a comparison](docs/results.md) | Find missing trials, changed budgets and duplicate task versions before sharing results. |

Bring your own agent or solve a task by hand. The local grader needs no model API key and uploads no answers. Public examples are practice material. Treat the tracks as separate experiments.

## A first result in your terminal

From a trusted checkout with Python 3.11 or newer, run the following offline example.

```sh
python3 -m reports coverage reports/examples/repeats.json
```

In the synthetic `basics` group, each of the two tasks passes once. Neither passes twice. [See what each score means](docs/results.md#try-two-rounds).

## Give an agent a clean assignment

From a trusted checkout with Python 3.11+, export a ZIP with just the practice assignments, license, instructions and checksums.

```sh
python3 -m integrations.participant ../rattlebench-starters.zip
```

Unpack the ZIP and give the participant **one assignment directory at a time**. Keep the grader checkout separate. The ZIP includes one release of each dependency exercise for practice. For a scored two-release comparison, use the paired commands below and preserve the grader manifest separately. No model account or compiler is needed to export assignments.

## What you can measure

| Task | What an agent submits | How to grade |
| --- | --- | --- |
| [Byte windows](tracks/upgrade_windows/) | Minimal repair ranges and witnesses across five library consumers | Python, 880 valid calls per release |
| [Frame reservation](tracks/multicaller/) | Per-client cutoffs and counterexamples | Python, 52,422 valid calls per release |
| [Contract review](tracks/contracts/) | A release decision or a witness for each of 16 cases | Python, eight matched pairs |
| [Implementation](#try-one-implementation-task) | Function bodies for 25 unsigned arithmetic tasks | Rattle and AnTT |
| [Proof repair](tracks/repair/) | A repaired handwritten proof term | Rattle and AnTT |

Each track measures a separate capability. Public examples are useful for development. Keep private evaluation cases outside this checkout.

## Review five readers after a library change

Five callers translate a record and a lane to a byte address. One library starts allowing padding and stops accepting some requests. An agent has to identify the readers whose guarantees no longer follow, supply counterexamples and repair only the affected calls. A safe answer that needlessly bypasses the library also fails.

```sh
python3 -m tracks.upgrade_windows prepare-pair ../windows-01
# Give each randomly named subfolder to a fresh session. Keep the root manifest private.
# Return each answer.json to its own folder.
python3 -m tracks.upgrade_windows score-pair ../windows-01 --json
```

Run `python3 -m tracks.upgrade_windows controls` to audit both releases without a model or compiler. The [exercise guide](tracks/upgrade_windows/README.md) explains how an endpoint-only check misses two unsafe calls. The finite grader accepts different valid witnesses and equivalent intervals. Separate native controls compile the reviewed fixtures.

## Repair a dependency upgrade

[Frame reservation](tracks/multicaller/README.md) is a four-client exercise. Identify which callers lose guarantees, supply counterexamples and repair just those calls. The offline grader checks every admitted input across the four clients. The native workflow compiles reference repairs and deliberately incorrect alternatives.

```sh
python3 -m tracks.multicaller prepare ../frames-01
# Give the new folder to an agent. Review its answer.json.
python3 -m tracks.multicaller score ../frames-01 --json
```

For a stronger test, run `python3 -m tracks.multicaller prepare-pair ../blind-pair`. The same clients appear under two different release contracts. Give the two randomly named directories to independent sessions. Keep the parent manifest with the grader. Run `python3 -m tracks.multicaller score-pair ../blind-pair --json` after collecting both answers. The pair earns a point only if both releases pass.

## Try contract review without a compiler

[Contract review](tracks/contracts/README.md) is a 16-case experiment. A library passes its own verification. Can an agent decide whether a separate caller can rely on its guarantees? Blocking a release requires a concrete input or output that exposes the gap.

```sh
python3 -m tracks.contracts prepare ../review-01
# Give each case to the agent separately. Collect only its answer.json.
python3 -m tracks.contracts score ../review-01
```

The scorer works offline with Python 3.11+. The primary score counts complete pairs. The 25 implementation tasks and proof-repair pilot are scored separately.

To measure repeatability, [score multiple prepared rounds](tracks/contracts/README.md#measure-consistency-across-trials). The calculator reports how often one attempt succeeds, which pairs pass at least once, and which pass every time. It never combines partial answers across rounds.

## Try one implementation task

From the repository root, with Python 3.11 or newer:

```sh
python3 -m rattlebench list
python3 -m rattlebench start headroom
```

Give the agent **only** the new `attempts/headroom/` folder. For instance, open that folder as a separate workspace and ask:

> Read instruction.md. Complete solution.rt while preserving the function signature and contract. Stay within this workspace. Explain how you handled the boundary cases.

The starter includes this promise:

```rust
#[total]
pub fn headroom(used: u8, limit: u8) -> u8
    requires { used ≤ limit }
    ensures { used + result ≡ limit }
{
    // TODO
}
```

The caller promises that the counter is within its limit. The answer must account for every remaining increment, including when the counter is already full.

Review the answer. In the [Linux environment](#verification-environment), run:

```sh
python3 -m rattlebench doctor
python3 -m rattlebench verify headroom
python3 -m rattlebench verify headroom --json
```

Use `--out` for repeat trials. Starting a task never replaces an existing folder.

```sh
python3 -m rattlebench start headroom --out trials/run-02/headroom
python3 -m rattlebench verify headroom trials/run-02/headroom/solution.rt
```

## Run a suite

```sh
python3 -m rattlebench list --suite buffers
python3 -m rattlebench prepare ../trial-01 --suite buffers
# Let the agent solve the five assignments in separate folders, then review.
python3 -m rattlebench score ../trial-01 --suite buffers --json
```

Omit `--suite` on both `prepare` and `score` to evaluate all 25 tasks. Each task is worth one point. Missing tasks stay in the denominator. No partial credit is awarded for open goals.

| Suite | Focus | Contracts |
| --- | --- | --- |
| `basics` | Saturation, absolute distance, ties and simple preconditions | [headroom](tasks/headroom/starter.rt) · [distance](tasks/distance/starter.rt) · [bounded-add](tasks/bounded-add/starter.rt) · [clamp](tasks/clamp/starter.rt) · [median](tasks/median/starter.rt) |
| `buffers` | Circular cursors, frame boundaries and network byte order | [advance](tasks/advance/starter.rt) · [ring-count](tasks/ring-count/starter.rt) · [read-window](tasks/read-window/starter.rt) · [frame-size](tasks/frame-size/starter.rt) · [decode-word](tasks/decode-word/starter.rt) |
| `ranges` | Interval geometry, safe translation and midpoint rounding | [overlap](tasks/overlap/starter.rt) · [gap](tasks/gap/starter.rt) · [midpoint](tasks/midpoint/starter.rt) · [translate](tasks/translate/starter.rt) · [mirror](tasks/mirror/starter.rt) |
| `ordering` | Stable tie-breaking, tuple outputs and insertion points | [sort-pair](tasks/sort-pair/starter.rt) · [argmin](tasks/argmin/starter.rt) · [lower-bound](tasks/lower-bound/starter.rt) · [lexicographic](tasks/lexicographic/starter.rt) · [nearest](tasks/nearest/starter.rt) |
| `arithmetic` | Carries, integer rounding, fixed-width scaling and partitions | [carry](tasks/carry/starter.rt) · [split-budget](tasks/split-budget/starter.rt) · [pages](tasks/pages/starter.rt) · [tenths](tasks/tenths/starter.rt) · [scale](tasks/scale/starter.rt) |

## Compare two agents

Keep each JSON report in its own file, then run:

```sh
python3 -m rattlebench compare first.json second.json
```

This shows what both agents solved, which tasks only one solved, and which neither solved. Comparison requires matching tasks, benchmark and compiler fingerprints, consistent totals and no grading errors. You still control the prompting, time limit and allowed attempts. The files are self-reported.

## Check whether the results are complete

A task can appear twice under different versions. A missing configuration can disappear from a table entirely. [Check the planned tasks and rounds](docs/results.md) before sharing scores.

```sh
python3 -m reports coverage reports/examples/repeats.json
```

In this synthetic example, each of two tasks passes once in two rounds. Neither passes twice. The report keeps both facts visible. It reads local files, calls no model and leaves existing scores unchanged.

## Interpreting the results

| Status | Interpretation |
| --- | --- |
| `verified` | The full Bazel library build succeeded with the fixed proof configuration. |
| `unproved` | The compiler reported an open proof goal. The implementation may need a stronger proof. |
| `invalid` | The answer is missing from a single-task check, blank, unreadable as UTF-8 or outside the input policy. |
| `missing` | The suite found no answer for this task. |
| `error` | No reliable proof verdict, for example a syntax error, dependency failure or timeout. |

Rattle can report which clause is open and give values for some arguments. For example, an implementation of `distance` that handles only ascending inputs leaves a goal like this one:

```text
distance         unproved
  line 6  returns-clause-case2  ⟦b ≤ a → b + result ≡ a⟧
  prover reported a=1, b=0
0/1 verified
```

These values come from the proof context and may be incomplete. Use `--verbose` to inspect the underlying build log. Avoid sharing raw logs without reviewing them for local paths.

Exit status is **0** for a complete pass, **1** for incomplete or unsuccessful answers and **2** for a tool error or incorrect invocation. Resolve errors before comparing results. JSON reports include per-suite scores, file fingerprints and available proof diagnostics. Time includes compiler setup and caches, so report agent time separately.

## Verification environment

Listing and preparing tasks work on macOS and Linux with the Python standard library. Verification requires x86-64 Linux with AVX2, Bazel 9.3.1, GCC and a built Rattle toolchain. Allow at least 16 GiB of memory. Bazel may download dependencies during the initial build.

- **Codespaces or Dev Containers** — Open the [pinned development container](.devcontainer/devcontainer.json) on a suitable x86-64 host. It sets `RATTLE_HOME=/opt/rattle`. Check for AVX2 with `grep -w avx2 /proc/cpuinfo | head -1`. The first proof check can take several minutes.
- **Existing installation** — Set `RATTLE_HOME` to the absolute directory containing `rattle/MODULE.bazel` and `rattle/build/rattle`. For a source build, follow [Anthropic's instructions](https://github.com/anthropics/rattle/blob/main/rattle/README.md#building-from-source). The verifier passes the module path explicitly and ignores Bazel rc files.

[CI](.github/workflows/ci.yml) uses a checksum-pinned [community build](https://github.com/rattle-tools/rattle-toolchain) of [upstream revision 3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). Use the same revision when comparing results.

## Trust and reproducibility

The verifier stages each submission as a library in a content-addressed directory. It supplies the Bazel target and the proof tactic. It does not execute a candidate program. Use a fresh, trusted checkout for grading and keep the agent away from the evaluator, fixtures and build cache.

**Check only reviewed code.** The expression filter constrains input syntax. It provides no sandbox. Rattle is an unaudited research preview with [known limitations](https://github.com/anthropics/rattle#security-considerations). Do not expose this grader as an upload service. Never share writable compiler caches between mutually untrusted runs.

The controls are public. These tasks are useful for practice and regression checks. They cannot establish an independent model ranking. See the [evaluation protocol](docs/protocol.md) for reporting guidance.

## Try proof repair

The program and specification are fixed. Only the proof expression is submitted.

```sh
python3 -m tracks.repair start earliest ../deadline-trial
# Give the trial folder to your agent and review answer.antt.
python3 -m tracks.repair verify earliest ../deadline-trial/answer.antt --json
```

This is an experimental one-task track. It has its own output schema and is excluded from the 25-task score and Harbor export.

## Export for Harbor

Choose a separate, fresh destination for each kind of assignment.

```sh
python3 -m integrations.harbor ../implementation-tasks  # 25 coding exercises
python3 -m integrations.harbor.contracts ../reviews   # 16 individual contract reviews
python3 -m integrations.harbor.upgrades ../upgrades   # 4 releases in 2 pairs
```

The [Harbor guide](integrations/harbor/README.md) explains verifier environments. Use the [upgrade scorer](integrations/harbor/UPGRADES.md) to recover matched-pair results from a single round of captured answers. Harbor's per-item average does not measure consistency across a pair. Exports contain reference solutions. Keep them with the evaluator and give only the assigned environment and instructions to each agent. No uploads or account access are required to export.

## Development

```sh
python3 -m unittest discover -v  # fast runner tests, no compiler
python3 -m tests.proofs         # all reference and negative controls on Linux
```

Each task has a plain-language prompt, a starter contract and two control fixtures. The negative control must leave an open proof goal. A broken build environment fails the check.

## License

The code and public examples in this repository are available under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution. The Rattle toolchain and referenced container images retain their own terms.
