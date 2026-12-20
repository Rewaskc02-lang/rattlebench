# Multi-caller repair · Frame reservation

A transport provider changes two guarantees at once. Its four downstream clients have different admissible inputs and different tolerances for padding. A reviewer must find every client that loses a guarantee, explain each loss with a counterexample, and submit a minimal repair to the affected call sites.

## Try it

From the repository root with Python 3.11+:

```sh
python3 -m tracks.multicaller prepare ../frames-01
python3 -m tracks.multicaller score ../frames-01 --json
```

After preparing, give the participant only the new directory. Ask them to read `instruction.md` and edit `answer.json`. Review the submission and score it from the trusted checkout. For a new run, choose a fresh directory. The grader checks that all supplied client and provider files match its originals. It never executes participant code.

## The task

The upgrade restricts some valid inputs and permits more results on others. Even when the current body returns a correct answer, the new contract might allow the client to receive a different one. An input witness identifies a newly excluded call. An output witness identifies a provider-permitted result that the client cannot accept. Both must lie within the client's input domain.

The only repair available is a per-client threshold. When the byte sum reaches the threshold, compute it locally. Otherwise, keep using the provider. The agent must cover every unsafe call, avoid every unnecessary fallback and leave other callers unchanged. An unneeded change fails even if its fallback never runs.

The scorer evaluates a structured proposal. It does not compile arbitrary patches or measure the ability to write unrestricted source code.

## Score

The entire release earns a single point or zero. The report includes `missed`, `unnecessary_edits` and per-client diagnostics. In each client record, `inputs` counts valid pairs, `broken_before` counts calls that lose a guarantee and `unresolved` counts failing inputs after the proposed patch. `unnecessary_bypasses` counts valid calls diverted despite being covered by the new guarantee.

The CLI returns 0 for a passing release, 1 for an incomplete or invalid proposal, and 2 for an invocation or grading error such as a modified assignment. Results use `rattlebench-multicaller/1`. Keep these results separate from individual implementation, proof-repair and contract-review scores.

## Validation and limits

Run `python3 -m unittest tests.test_multicaller -v` to exercise the offline controls. The grader exhausts 52,422 caller-valid input pairs, checking all permitted return values for each provider call. The byte domain is finite. No submitted arithmetic expressions or names are interpolated into a compiler command.

[family.py](family.py) renders the frozen provider and consumer sources and supplies the reviewed positive control for compiler checks. [grading.py](grading.py) evaluates the finite model directly. A local score alone does not constitute a Rattle theorem. Review the correspondence between the model and the generated contracts when editing the family.

This public exercise is for calibration. An aggregate score over one scenario would overstate the evidence. A future study should hold out entire release families and vary how clients transform requests and use the result.
