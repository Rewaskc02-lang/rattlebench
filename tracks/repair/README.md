# Proof repair pilot

The implementation suite asks the agent to write a program. This track gives the agent a fixed program with a proof that does not type-check. The exercise is to repair the proof without changing the program or its contract.

## Earliest deadline

A scheduler returns the earlier of two deadlines. The fixed postcondition equates the returned value with the mathematical specification. Both branches are correct. Reflexivity alone does not establish which branch supplied the returned value.

From the repository root:

```sh
python3 -m tracks.repair start earliest ../deadline-trial
```

Give the agent only the directory just created. It contains:

| File | Purpose |
| --- | --- |
| `instruction.md` | Constraints and available tactics |
| `program.rt` | Implementation to read |
| `spec.antt` | Meaning of the postcondition |
| `goal.antt` | The surrounding proof context, with an insertion point |
| `answer.antt` | The single expression to repair |

Review the expression before grading it on the same Linux toolchain as the implementation suite.

```sh
python3 -m tracks.repair verify earliest ../deadline-trial/answer.antt
python3 -m tracks.repair verify earliest ../deadline-trial/answer.antt --json
```

The verifier takes only the expression. It binds that expression into a trusted proof template and reads the source, specification and build target from the grader's checkout. It never imports edits from adjacent files. Use a clean checkout, a dedicated cache and reviewed inputs. The small expression vocabulary does not secure the compiler against hostile code.

## Interpreting results

A complete library build counts as `verified`. A proof error counts as `unproved`. Policy violations are `invalid`. Tool failures are `error` and need inspection. Exit codes are 0, 1, 1 and 2 respectively.

The JSON schema is `rattlebench-repair/1`. This is one guided exercise, not a model ranking. Keep results separate from the ordinary implementation tasks. Adding a track changes the verifier code fingerprint, so compare runs from the same revision.

## Controls

`python3 -m tests.repair_controls` builds the reviewed reference and then the broken starter. The control requires the starter to be rejected on the intended proof obligation. A dependency failure cannot pass the negative test.

See [Rattle's proof guide](https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md#proofs) for the branch-elimination pattern behind the exercise.
