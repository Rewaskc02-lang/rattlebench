# Run the public dependency upgrades in Harbor

From a trusted RattleBench checkout with Python 3.11 or later, export into a new directory.

```sh
python3 -m integrations.harbor.upgrades ../upgrade-tasks-01
```

This writes four independent Harbor 1.4 tasks, two [frame reservation](../../tracks/multicaller/README.md) releases and two [byte window](../../tracks/upgrade_windows/README.md) releases. Each directory uses an opaque `upgrade-<id>` name derived from that release's benchmark fingerprint. Exports from the same revision have identical contents. Existing destinations are refused.

## Run one attempt per release

Give each agent a fresh session with one task's instruction and agent environment. In `/app` it sees the old and proposed provider contracts, the callers in `clients/` and the starter `answer.json`. Keep the checkout, task directories, `solution/`, `tests/`, other sessions and their feedback out of reach. These public tasks support calibration and regression testing. Stable names and public controls allow memorization.

The agent edits only `/app/answer.json`. This is the sole declared artifact. The separate verifier runs without networking and checks the proposal against a trusted finite model. It reads at most 4 KiB plus one byte to detect oversize input. It never executes submitted code. Changes to other workspace files cannot change the model. The image is pinned by digest and must be available to the runner.

With Harbor 0.30.0 and a configured container backend, the following local controls should yield four ones and four zeros, respectively.

```sh
harbor run --path ../upgrade-tasks-01 --agent oracle
harbor run --path ../upgrade-tasks-01 --agent nop
```

An individual reward is 1 for a complete, safe, minimal repair with valid witnesses. Incorrect, missing and malformed submissions earn 0. Investigate failed trials and missing rewards as infrastructure errors before scoring a round.

## Score a matched round

**The Harbor average measures individual releases.** Each family earns its own pair point only when both releases pass in the same round. Never pool successes across attempts or combine the families into a single score.

1. After all four attempts close, collect static copies of the four answers. Preserve the task directory names from the export. In Harbor 0.30.0 the declared artifact lives at `<trial>/artifacts/app/answer.json`.
2. Use a fresh folder per round. Put each answer at `../upgrade-round-01/<task-directory-name>/answer.json`. Leave a task folder empty only for a confirmed missing submission. Keep logs and other files outside the round.
3. From the same trusted checkout, run the following command.

```sh
python3 -m integrations.harbor.upgrades --score ../upgrade-round-01
```

The command regrades the answers and prints JSON using schema `rattlebench-harbor-upgrades/1`. Read `families.frames.pair_score` and `families.windows.pair_score` separately. Each family includes `releases_passed`, `releases_total` and per-task `results`. For instance, one passing release out of two gives that family a pair score of 0. The scorer checks the folder inventory and rejects linked answers. It cannot authenticate a round, determine who submitted answers or tell whether sessions shared state.

Exit code 0 means every release passed, 1 means at least one submission failed, and 2 indicates an invocation or grading error.

## Check the integration offline

```sh
python3 -m unittest tests.test_harbor_upgrades -v
```

The tests compare independent exports, check the agent file inventory, and run the oracle and verifier scripts in local subprocesses with paths adjusted for the test directory. They exercise missing answers, copied repairs, damaged verifier inputs and partial pairs. This check requires neither Harbor nor Docker.

## Verification evidence

We ran the four tasks with Harbor 0.30.0 and Docker using separate offline verifiers. Each reference received 1 and each untouched starter received 0. We collected the eight answer artifacts and replayed them with the round scorer. Each family earned 1 for the complete reference pair and 0 for the untouched pair. These controls test the pipeline and make no claims about agent performance.
