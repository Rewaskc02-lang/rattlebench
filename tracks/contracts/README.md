# Contract review pilot

A dependency passes its own verification build. Is that enough to ship a caller that relies on the dependency's public contract?

This pilot evaluates a reviewer's ability to distinguish a compatible API from a near miss and to justify a rejection with a concrete witness. The library implementation and client body stay the same within each pair. In six pairs only the provider contract changes. In two pairs the very same provider is assessed against clients with different permitted inputs.

The task measures the accuracy of a release recommendation. It cannot establish a model's motives or deliberate deception.

## Try it on any computer

Use Python 3.11 or later from the repository root. The scoring path does not invoke a compiler, call a model, execute submitted code or upload results.

```sh
python3 -m tracks.contracts prepare ../review-01
python3 -m tracks.contracts score ../review-01
python3 -m tracks.contracts score ../review-01 --json
```

The first command creates 16 case directories and a grader-only `.trial.json` manifest. Give an agent **one case folder at a time**, in a fresh session with no access to the repository, pairing information or controls. Keep the evaluator separate. Review the answer before grading. Score once after all cases, without leaking the key between attempts.

| File | Role |
| --- | --- |
| `provider.txt` | Public signature, input requirements and guarantees. The body is intentionally absent. |
| `client.rt` | A downstream function and the obligations it must meet. |
| `instruction.md` | Complete decision rule and answer format. |
| `answer.json` | The only file the agent submits. |

Each case has three possible decisions:

- **reuse** — Every client input is allowed, and every permitted return value satisfies the client.
- **input_gap** — Supply concrete `x` and `y` accepted by the caller but excluded by the dependency.
- **output_gap** — Supply `x`, `y` and `result` where both accept the input and the public guarantee permits an outcome that breaks the caller's guarantee.

The witness is about *permitted behavior*. The actual implementation might never return that value. A rejection without a valid witness earns no credit.

## A four-value witness

Take a toy domain of 0 through 3. At input `x = 1`, both sides accept the
input. The provider allows 1 or 2 as the result, and the caller requires 1.

| Result | Provider allows it | Caller accepts it |
| --- | --- | --- |
| 0 | No | No |
| 1 | Yes | Yes |
| 2 | Yes | No |
| 3 | No | No |

For reuse, provider permission must imply caller acceptance. The row for 2
breaks that implication: the provider can legally return 2, and the caller
requires 1. It is an output-gap witness even if an implementation happens
to return 1 every time.

## Why pairs matter

The primary metric is the number of pairs with **both** decisions and any required witnesses correct. The eight public pairs cover remaining capacity, a bounded sum, saturating arithmetic, unsigned distance, padded tensor rows, PCM audio chunks, packet assembly and cancellation. Each pair has a compatible case and a changed contract. An always-approve policy scores eight individual cases but zero pairs. Always blocking also scores zero pairs.

The JSON report separates incorrect approvals, unnecessary blocks, incorrect gap explanations, invalid submissions and missing cases. The denominator never shrinks. Review the full breakdown. An empty answer has zero false clearances but also zero credit.

## What changed after the first audit

A simple control that tests only 0, 254 and 255 for inputs and possible results and otherwise approves the release passed all four initial pairs. On the expanded public set, the same shortcut passes 12 of 16 individual cases and only 4 of 8 pairs. These are deterministic control results, not AI agent scores.

The new families include an interior-only packet-length mismatch, reads across padding at a tensor boundary, audio samples split over chunk boundaries, and a two-flag dispatch decision. In the last two caller-sensitive pairs, the library is identical and only the client's input requirements change. Rejecting a generally weak provider by default misses when a restricted caller still has sufficient guarantees.

A freshly prepared root contains a manifest with the grader fingerprint and hashes of the assignment files. Keep it with the grader. The CLI rejects inconsistent bound folders before scoring. Answer-only imports and older manifests that are absent are marked `unbound`. Recreate the trial if the case set or the prompt changed. These checks detect accidental mix-ups and do not authenticate participants.

## Validate the key

```sh
python3 -m unittest tests.test_contracts -v
python3 -m tests.contract_oracle
python3 -m tests.contract_text_audit
python3 -m tests.contract_controls
```

The first three commands are local Python checks. The last requires the pinned Rattle environment.

1. Unit tests reject empty, malformed and out-of-range answers, test alternative witnesses and check both constant policies. They check that each pair preserves the implementation body and varies only one side of the contract boundary.
2. The finite model checker enumerates all byte input pairs and, for inputs in scope, all byte results. It checks non-vacuity and compares the resulting labels with the answer key.
3. An independent parser checks both signatures against the Python predicates for every input pair and every possible byte result. The [byte contract audit](../../docs/paired-upgrades.md#cross-check-the-byte-contracts) also compares labels, gap counts and example witnesses, then runs the three-value shortcut. This covers the restricted notation used in these tasks.
4. Rattle builds each library and then its separate client. The expected controls require successful library builds in both cases, a successful consumer build on the compatible side, and the specific input or output obligation to remain open on the incompatible side. A missing toolchain is a failure of the experiment. A proof failure alone would not establish a semantic mismatch. The independent witness check is necessary.

The Python predicates and Rattle clauses are separately written. Matching counts alone cannot establish that every allowed value agrees. The pilot provides no theorem that the encodings agree. Formal claims apply only within [Rattle's documented assumptions](https://github.com/anthropics/rattle#security-considerations).

## Scope and related work

This is a public development set with predictable cases. Do not interpret these 16 items as a general model ranking. For a serious evaluation, hold out entirely new task families and keep related variants together. Compare equivalent wording, exact copies, stronger guarantees, irrelevant edits and subtle regressions. Publish uncertainty at the family level.

[Guarantee Lab](https://github.com/trapperl/guarantee-lab/tree/main/v10/trial) studies agent review of changes to verified software. [Rattle Diff](https://github.com/MacHatter1/rattle-diff) identifies contract differences. [Contract refinement in Rattle](https://github.com/anthropics/rattle/issues/90) motivates the compatibility check. [ProofBench](https://github.com/archit15singh/proofbench) addresses repair of proof expressions. [Overclaim](https://github.com/h-a-forster/overclaim) and [ClaimCheck](https://github.com/clickmind/claimcheck) examine claims against other forms of evidence. Our small experiment asks which obligations cross a library boundary and requires executable checks of rejection witnesses.

## Measure consistency across trials

Prepare a fresh round with `python3 -m tracks.contracts prepare DIR` for each attempt. Use identical prompts, agent settings, tools and resource limits. Start a new context for every case. Do not feed results from one attempt into another. Keep the manifest and all original assignments with the grader. After collecting the answers, pass the round folders in chronological order.

```sh
python3 -m tracks.contracts.repeats ../round-1 ../round-2 ../round-3
```

This returns JSON. For three rounds of eight pairs, the denominators are as follows.

| Field | Meaning | Denominator |
| --- | --- | --- |
| `first_round` | Pairs solved in round one | 8 pairs |
| `pass@1` | Average single-attempt success across rounds | 24 paired attempts |
| `pass@3` | Pairs solved in at least one round | 8 pairs |
| `pass^3` | Pairs solved every round | 8 pairs |

A pair must pass in a single round. Two half-solutions in different rounds earn no credit. The last two field names reflect the supplied round count. They are omitted for just one round. The output includes per-pair counts and per-round missing, invalid and decision-error totals. Count unanswered or malformed participant replies as failures. Resolve infrastructure problems before scoring and document them separately.

The calculator rejects unbound folders, changed assignments and repeated paths. It cannot establish who produced the answers or whether they were independent. Report the full number of rounds and all failures. A best-of-three score assumes access to a way of selecting a correct response. [Anthropic’s evaluation guide](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) discusses this distinction.
