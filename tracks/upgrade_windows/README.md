# Matched upgrades · Byte windows

Five readers translate a record and a lane into a byte offset. Each calls a shared `seek` provider and turns its response into one of three region numbers. An upgrade can exclude a request or permit a position that crosses a region boundary. A reader that can receive a different position may still return the right region.

This public development exercise tests whether a participant can diagnose both kinds of breakage and bypass the provider on exactly the unsafe calls. It complements the [frame-reservation exercise](../multicaller/README.md), where each affected caller needs one threshold. Here a single reader may need several disjoint fallback intervals.

## Run a matched trial

Use Python 3.11+ from the repository root. Preparing and scoring assignments require only the standard library.

```sh
python3 -m tracks.upgrade_windows prepare-pair ../windows-01
# Collect one answer.json from each independent session.
python3 -m tracks.upgrade_windows score-pair ../windows-01 --json
```

1. Choose a fresh destination. Keep the parent folder and its `.pair.json` manifest with the grader.
2. Give each randomly named subdirectory to a separate fresh session. Ask each participant to read [instruction.md](instruction.md) and edit only `answer.json`. Withhold feedback until both attempts have closed.
3. Collect each answer in its original subdirectory. Grade a static copy from the same trusted checkout. Keep logs, editor files and result JSON outside the pair directory.

Only `provider-new.txt` differs between assignments. The proposed contracts move two bounds by one byte each. The provider implementation, all caller code and the old contract remain fixed. The provider body stays out of the participant folders.

For an individual development run use `prepare DIR --version new` and `score DIR --version new --json` with the same module. The second version is `alternate`. A single result is reported separately from a matched trial.

## What earns a point

The scorer enumerates 880 reader-valid input pairs per release. Both proposed contracts break 13 calls across three readers. One affected reader changes between releases, and a shared reader needs different fallback boundaries. Matching the total number of broken calls cannot establish that a repair is correct.

For each affected reader, submit inclusive byte ranges over translated offsets. Supply a concrete counterexample for each applicable kind of gap. An excluded request needs the record, lane and computed offset. An output counterexample also needs a provider-permitted position that causes a wrong region.

The scorer accepts every valid witness and compares the set of calls bypassed. Range order, overlap, equivalent splits and differences confined to unreachable offsets do not affect that set. Editing a compatible reader fails even when its proposed guard never runs.

| Report field | Meaning |
| --- | --- |
| `input_gaps` | Calls outside the proposed provider domain |
| `output_gaps` | Admitted calls with at least one permitted position in the wrong region |
| `unresolved` | Unsafe calls still reaching the provider |
| `unnecessary_bypasses` | Safe calls diverted to local fallback |
| `missed`, `unnecessary_edits` | Affected readers omitted and compatible readers edited |

Each release earns either zero or one. The pair earns **one point only if both releases pass**. JSON uses `rattlebench-upgrade-windows-pair/1`, with `releases_passed` and a `results` entry per folder using `rattlebench-upgrade-windows/1`. Exit codes are 0 for success, 1 for an unsuccessful or invalid submission and 2 for a grading or invocation error.

The grader treats answers as data and never executes them. It checks frozen files byte for byte, rejects unexpected directory entries, links and malformed manifests, and binds the manifest to a benchmark fingerprint. A missing or malformed answer earns zero. These checks assume a trusted grader and a static directory. They do not authenticate the submitter or prevent a concurrent writer from changing files.

## Check the exercise

```sh
python3 -m unittest tracks.upgrade_windows.test_windows -v
python3 -m tracks.upgrade_windows controls --json
```

[The offline audit](audit.py) parses the participant-visible provider rules and reader code independently of the scoring model. It partitions the byte domain into regions and checks the provider relation on every request byte. For each valid reader input, it tests the witness with the correct offset and every possible position byte, plus the witness without a position. That gives 226,160 checks per release. It also compares the grader against 1,280 single-offset guards per release and exercises 20 policies including copied answers, unnecessary edits and shortened ranges. Keep audit output with the grader.

One control checks only each reader's maximum input and the highest offset of each candidate output window. That takes 12 probes on one release and 11 on the other. The samples reader can request offsets 117 and 118, but the next offset, 119, falls between records. The shortcut incorrectly assumes that an unreachable endpoint makes the whole interval safe. It identifies the right readers but leaves two calls unsafe in each release.

The `timeline_interval` control keeps the correct readers and witnesses for both kinds of failure. It changes just one interval in the timeline repair. An independent enumeration of the displayed contracts finds the same three outcomes on both releases.

| Timeline change | Score | What the audit finds |
| --- | --- | --- |
| Omit 190–191 | 0 | Record 37, lanes 3 and 4 still reach the provider at offsets 190 and 191. No safe call is bypassed. |
| Restore 190–191 | 1 | Every unsafe call is covered and every safe call still uses the provider. |
| Extend through 192 | 0 | Record 38, lane 0 is a safe call at offset 192 and is bypassed unnecessarily. |

Offset 191 may move across the boundary at 193. Offset 192 must stay at 192. This control runs only in the evaluator and adds no participant files.

On a [supported Rattle host](../../README.md#verification-environment), run the native controls.

```sh
python3 -m tracks.upgrade_windows native
```

[Native controls](native.py) stage 31 reviewed provider/caller pairs in separate crates. They check old and new releases, reference repairs, and guards shortened by one unsafe position. Negative cases require an open proof goal for the intended precondition or return clause. Each distinct failure is exercised in isolation. Compiler errors fail the control. Participant answers never enter these builds.

## Limits

The region map is monotone, and an admitted call can only move forward. For this family, comparing the requested region with the region at the **largest permitted position** suffices to detect an output gap. The exhaustive audit also tests interior results because any violating position is a valid witness. This exercise cannot establish that a participant can reason about nonmonotone consumers or arbitrary sets of outcomes.

The score measures a structured repair proposal over a finite byte model. It provides no proof for participant-written Rattle code. The audit recognizes this specific contract grammar. Random aliases remove a naming cue, while the public contracts and controls remain available for memorization. Report this development pair separately from holdout results and other task families.
