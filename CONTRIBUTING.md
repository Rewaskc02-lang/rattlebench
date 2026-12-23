# Contributing to RattleBench

You can help without a model account or a Rattle compiler. Try a public
exercise, point out an ambiguous instruction or show a small example
where a report might mislead a reader.

## Read a sample result

From the repository root with Python 3.11 or newer, run the
[synthetic example](reports/examples/repeats.json).

```sh
python3 -B -m reports coverage reports/examples/repeats.json
```

Look at `basics`. Both tasks pass at least once, but neither passes
twice. If that distinction was hard to find, a wording change to the
[reporting guide](docs/results.md) is a useful first contribution.

## Pick a check

| Area | Command |
| --- | --- |
| Browse [implementation tasks](tasks/) | `python3 -B -m rattlebench list` |
| Compare the finite contract models with the answer key | `python3 -B -m tests.contract_oracle` |
| Check both [byte-window upgrades](tracks/upgrade_windows/) | `python3 -B -m tracks.upgrade_windows controls` |
| Run the Python test suite | `python3 -B -m unittest discover -v` |

For native proof changes, follow the [Linux setup](README.md#verification-environment).
Use `python3 -m rattlebench doctor` to check the environment, then choose
the relevant control in [the verification workflow](.github/workflows/ci.yml).

## Propose a task or scoring change

Start with a public toy problem. Explain what a correct answer must do
and give a plausible mistake the grader should catch. The
[task guide](docs/protocol.md#adding-a-task) covers starters and fixtures.
For a two-release comparison, follow the
[paired upgrade checklist](docs/paired-upgrades.md).

In your [issue](https://github.com/rattle-stack/rattlebench/issues/new/choose)
or pull request, identify the track, revision and checks you ran. Call out
changes to prompts, contracts or grading that affect score comparisons.
Count a missing run or a broken toolchain separately from an incorrect answer.

Use synthetic data in public examples. Keep private tasks, participant
responses, credentials and unpublished evaluation material out of issues
and patches.
