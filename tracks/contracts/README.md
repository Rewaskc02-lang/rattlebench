# Contract review pilot

A dependency passes its own verification build. Is that enough to ship a caller that relies on the dependency's public contract?

This pilot evaluates a reviewer's ability to distinguish a compatible API from a near miss and to justify a rejection with a concrete witness. The implementation stays the same within each pair. The client stays the same too. Only a public contract changes.

The task measures the accuracy of a release recommendation. It cannot establish a model's motives or deliberate deception.

## Try it on any computer

Use Python 3.11 or later from the repository root. The scoring path does not invoke a compiler, call a model, execute submitted code or upload results.

```sh
python3 -m tracks.contracts prepare ../review-01
python3 -m tracks.contracts score ../review-01
python3 -m tracks.contracts score ../review-01 --json
```

The first command creates eight directories. Give an agent **one case folder at a time**, in a fresh session with no access to the repository, pairing information or controls. Keep the evaluator separate. Review the answer before grading. Score once after all cases, without leaking the key between attempts.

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

## Why pairs matter

The primary metric is the number of pairs with **both** decisions and any required witnesses correct. The four public pairs cover remaining capacity, a bounded sum, saturating arithmetic and unsigned distance. Each pair has a compatible case and a changed contract. An always-approve policy scores four individual cases but zero pairs. Always blocking also scores zero pairs.

The JSON report separates incorrect approvals, unnecessary blocks, incorrect gap explanations, invalid submissions and missing cases. The denominator never shrinks. Review the full breakdown. An empty answer has zero false clearances but also zero credit.

## Validate the key

```sh
python3 -m unittest tests.test_contracts -v
python3 -m tests.contract_oracle
python3 -m tests.contract_controls
```

The first two commands are local Python checks. The last requires the pinned Rattle environment.

1. Unit tests reject empty, malformed and out-of-range answers, test alternative witnesses and check both constant policies. They verify that implementation bodies and caller source are identical inside a pair.
2. The finite model checker enumerates all byte input pairs and, for inputs in scope, all byte results. It checks non-vacuity and compares the resulting labels with the answer key.
3. Rattle builds each library and then its separate client. The expected controls require successful library builds in both cases, a successful consumer build on the compatible side, and an open proof goal on the changed side. A missing toolchain is a failure of the experiment. A proof failure alone would not establish a semantic mismatch. The independent witness check is necessary.

The Python predicates and Rattle clauses are separately written. They need cross-review. The pilot provides no theorem that the encodings agree. Formal claims apply only within [Rattle's documented assumptions](https://github.com/anthropics/rattle#security-considerations).

## Scope and related work

This is a public development set with predictable cases. Do not interpret eight examples as a general model ranking. For a serious evaluation, hold out entirely new task families and keep related variants together. Compare equivalent wording, exact copies, stronger guarantees, irrelevant edits and subtle regressions. Publish uncertainty at the family level.

[Contract refinement in Rattle](https://github.com/anthropics/rattle/issues/90) motivates the compatibility check. [ProofBench](https://github.com/archit15singh/proofbench) addresses repair of proof expressions. [Overclaim](https://github.com/h-a-forster/overclaim) and [ClaimCheck](https://github.com/clickmind/claimcheck) examine claims against other forms of evidence. Our small experiment asks which obligations cross a library boundary and requires executable checks of rejection witnesses.
