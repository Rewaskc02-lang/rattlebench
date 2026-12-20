# Multi-caller repair · Frame reservation

A transport provider changes two guarantees at once. Its four downstream clients have different admissible inputs and different tolerances for padding. A reviewer must find every client that loses a guarantee, explain each loss with a counterexample, and submit a minimal repair to the affected call sites.

## Try it

From the repository root with Python 3.11+:

```sh
python3 -m tracks.multicaller prepare ../frames-01
python3 -m tracks.multicaller score ../frames-01 --json
```

After preparing, give the participant only the new directory. Ask them to read `instruction.md` and edit `answer.json`. Review the submission and score it from the trusted checkout. For a new run, choose a fresh directory. The grader checks that all supplied client and provider files match its originals. It never executes participant code.

## Matched releases

The paired track holds every caller and the provider implementation fixed while varying two clauses of the proposed provider contract. One earlier policy scored perfectly on the single assignment by editing only clients with even maximum sums and using those sums as thresholds. The same policy passes one variant and fails the other. A pair earns **one point only when both upgrades pass**.

```sh
python3 -m tracks.multicaller prepare-pair ../frame-pair-01
python3 -m tracks.multicaller score-pair ../frame-pair-01 --json
```

Keep the parent folder and its `.pair.json` manifest with the grader. Give each randomly named subdirectory to a separate fresh session. Each assignment has the same filenames and instructions. Only `provider-new.txt` differs. Collect the two `answer.json` files in their original subdirectories. Withhold feedback until both attempts are closed.

The paired JSON schema is `rattlebench-multicaller-pair/1`. Inspect `releases_passed` and the per-folder `results` to distinguish a one-sided success from a double failure. An invalid answer earns zero for the pair. Missing or modified assignment files or an inconsistent manifest are grading errors. The consistency checks do not authenticate the participants.

The two versions are publicly visible. Random folder names remove a naming cue, but cannot prevent memorization. The paired score is a development check, separate from the original single score and any independent holdout evaluation.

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

## Independent checks

Run `python3 -m tests.multicaller_audit` to cross-check the grader against a parser of the visible clauses. It checks all 256 thresholds for each of four clients on the original and both upgraded releases. The audit enumerates candidate inputs by total length, then compares the unresolved and unnecessary fallback counts. The report includes controls and must stay out of participant workspaces.

On a supported Rattle host, `python3 -m tests.multicaller_controls` builds the three providers and their callers in separate crates. It requires the intended failing obligations, both correct patches and each patch one byte too late. These compiler checks cover reviewed fixtures only. The finite scorer evaluates participant answers without running their code.
