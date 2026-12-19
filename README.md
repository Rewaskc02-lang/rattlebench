# RattleBench

[![Proof controls and runner tests](https://github.com/rattle-stack/rattlebench/actions/workflows/ci.yml/badge.svg)](https://github.com/rattle-stack/rattlebench/actions/workflows/ci.yml)

Give a coding agent a small [Rattle](https://github.com/anthropics/rattle) function with a fixed contract. Have it fill in the body. Check the answer with Rattle and AnTT, then export a local score.

**Bring your own agent.** The grader calls no model API, needs no model credentials and uploads no results. You can also solve the tasks by hand. This independent pilot measures implementation under a fixed automatic proof tactic. It does not measure handwritten proof generation.

## Try one task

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
python3 -m rattlebench verify headroom
python3 -m rattlebench verify headroom --json
```

Use `--out` for repeat trials. Starting a task never replaces an existing folder.

```sh
python3 -m rattlebench start headroom --out trials/run-02/headroom
python3 -m rattlebench verify headroom trials/run-02/headroom/solution.rt
```

## The pilot suite

| Task | What the implementation must handle |
| --- | --- |
| [Headroom](tasks/headroom/starter.rt) | A caller-provided bound and an exact result |
| [Unsigned distance](tasks/distance/starter.rt) | Both argument orders and equality |
| [Bounded addition](tasks/bounded-add/starter.rt) | Saturation without overflowing an intermediate byte |
| [Clamp](tasks/clamp/starter.rt) | Values below, inside and above a closed interval |
| [Median](tasks/median/starter.rt) | Six orderings, including ties |

Run `python3 -m rattlebench score attempts --json` to grade all five. A missing answer stays in the denominator. If the compiler or environment fails, fix it before comparing scores.

| Status | Interpretation |
| --- | --- |
| `verified` | The full Bazel library build succeeded with the fixed proof configuration. |
| `unproved` | The compiler reported an open proof goal. This alone does not establish that the algorithm is wrong. |
| `invalid` | The input is missing from a single-task check, unchanged, unreadable as UTF-8 or outside the expression policy. |
| `missing` | The suite found no answer for this task. |
| `error` | No reliable proof verdict, for example a syntax error, dependency failure or timeout. |

Exit status is **0** for a complete pass, **1** for incomplete or unsuccessful answers and **2** for a tool error or incorrect invocation. JSON includes source and starter fingerprints for submitted answers. Timing includes compiler setup and caches. It is not a measure of agent speed.

## Verification environment

Listing and preparing tasks work on macOS and Linux with the Python standard library. Verification requires x86-64 Linux with AVX2, Bazel 9.3.1, GCC and a built Rattle toolchain. Allow at least 16 GiB of memory. Bazel may download dependencies during the initial build.

- **Codespaces or Dev Containers** — Open the [pinned development container](.devcontainer/devcontainer.json) on a suitable x86-64 host. It sets `RATTLE_HOME=/opt/rattle`. Check for AVX2 with `grep -w avx2 /proc/cpuinfo | head -1`. The first proof check can take several minutes.
- **Existing installation** — Set `RATTLE_HOME` to the absolute directory containing `rattle/MODULE.bazel` and `rattle/build/rattle`. For a source build, follow [Anthropic's instructions](https://github.com/anthropics/rattle/blob/main/rattle/README.md#building-from-source). The verifier passes the module path explicitly and ignores Bazel rc files.

[CI](.github/workflows/ci.yml) uses a checksum-pinned [community build](https://github.com/rattle-tools/rattle-toolchain) of [upstream revision 3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). Use the same revision when comparing results.

## Trust and reproducibility

The verifier stages each submission as a library in a content-addressed directory. It supplies the Bazel target and the proof tactic. It does not execute a candidate program. Use a fresh, trusted checkout for grading and keep the agent away from the evaluator, fixtures and build cache.

**Check only reviewed code.** The expression filter is an input constraint, not a sandbox. Rattle is an unaudited research preview with [known limitations](https://github.com/anthropics/rattle#security-considerations). Do not expose this grader as an upload service. Never share writable compiler caches between mutually untrusted runs.

The controls are public. These tasks are useful for practice and regression checks. They cannot establish an independent model ranking. See the [evaluation protocol](docs/protocol.md) for reporting guidance.

## Development

```sh
python3 -m unittest discover -v  # fast runner tests, no compiler
python3 -m tests.proofs         # all reference and negative controls on Linux
```

Each task has a plain-language prompt, a starter contract and two reviewed fixtures. The negative control must leave an open proof goal. A broken build environment fails the check.
