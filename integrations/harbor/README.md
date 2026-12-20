# Local Harbor export

Use Python 3.11 or later from the RattleBench root. The exporter needs no Harbor installation or account. Choose a new destination.

```sh
python3 -m integrations.harbor ../tasks-01 --task headroom
python3 -m integrations.harbor ../tasks-02 --suite ranges
python3 -m integrations.harbor ../tasks-03
```

The final command exports all 25 exercises. Nothing is uploaded.

## Bundle layout

- `instruction.md` gives the assignment. The agent's image receives just the starter `/app/solution.rt` in its working directory.
- `task.toml` declares a [separate verifier](https://docs.harborframework.com/tasks/verifier) and one [artifact](https://docs.harborframework.com/tasks/artifacts), `/app/solution.rt`.
- `solution/solve.sh` writes the reference answer for the Harbor oracle. Keep this file outside the agent environment.
- `tests/` contains the trusted starter, proof template, evaluator and verifier image. A verified answer earns 1. A missing or invalid submission or an open proof goal earns 0. A tool error leaves no reward. Review such runs before scoring.

Use the bundles with reviewed, trusted code in isolated research environments. The evaluator needs x86-64 Linux with AVX2, 16 GiB memory and network access for initial Bazel dependencies. The development image includes Rattle. Its default verifier timeout is 30 minutes. Building each task in a cold sandbox can take substantially longer than the CLI's shared, trusted development cache.

## Check compatibility

The format targets [Harbor 1.4 task definitions](https://docs.harborframework.com/tasks/configuration). With the optional `harbor==0.30.0` package installed in a separate Python 3.12 environment, validate the generated directories from that environment:

```python
from pathlib import Path
from harbor.models.task.task import Task

for path in sorted(Path("../tasks-03").iterdir()):
    task = Task(path.resolve())
    assert task.config.verifier.environment_mode == "separate"
```

Run `python3 -m tests.harbor_smoke` in the RattleBench grading environment to exercise the exported grader against a trusted reference and negative control. This uses a Python subprocess and the real compiler. It does not start Harbor's orchestrator.

The exports are intended for local experimentation. Kaggle hosting and machine compatibility have not been established. Do not expose the Rattle toolchain to unreviewed submissions.

## Separate contract review export

```sh
python3 -m integrations.harbor.contracts ../review-tasks-01
```

This command exports the [16 public contract review items](../../tracks/contracts/README.md) independently of the implementation suite. Use fresh sessions. An agent receives a provider signature, client and JSON answer template. Only `/app/answer.json` transfers to the second environment. The Python verifier checks the decision and witness, with no Rattle compiler or model call. The pinned image must be available before a network-isolated run.

The per-item reward is 1 for a correct submission and 0 otherwise. **The Harbor average is an item score.** To calculate the primary matched-pair score, collect each submitted JSON file under `<run>/<case-id>/answer.json` and run `python3 -m tracks.contracts score <run> --json`. Keep the answer key and pairing out of the participant workspace. A failed container or missing reward is an infrastructure error. Investigate it separately.

The development checks load the generated verifier scripts with a reference and blank input. We validated the first eight case directories with Harbor 0.30.0. For the initial flint case, separate local Harbor trials awarded 1 to the oracle and 0 to the no-action agent. These are pipeline checks, not agent performance results. A Docker smoke test on the saturation case used a 512 MiB verifier with networking disabled and produced rewards of 1 and 0. This does not establish that Kaggle has accepted the tasks or that its infrastructure can run them.

## Separate upgrade export

Run `python3 -m integrations.harbor.upgrades ../upgrade-tasks` for four independent assignments covering frame reservation and byte windows. The [upgrade guide](UPGRADES.md) explains how to run the controls and recover separate family scores from the four captured JSON files. The full export includes verifier code and reference answers. Keep those outside the agent workspace.
