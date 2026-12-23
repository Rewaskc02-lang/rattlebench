# RattleBench · Upgrade Review

[Open the Kaggle leaderboard](https://www.kaggle.com/benchmarks/devpratapsingh05/rattlebench-upgrade-review) · [Benchmark Almanac](https://www.benchmarkalmanac.com/benchmarks/rattlebench-upgrade-review/) · [Run a local exercise](../README.md#review-five-readers-after-a-library-change)

A function can still be correct under its own new contract while a program that calls it loses a guarantee. A model must work out what changed, locate the affected calls and give a precise repair or counterexample. Returning a plausible explanation alone earns no credit.

## What a score means

The public board has six equally weighted tasks. Each one presents two changes in separate chats. Both answers must pass the deterministic grader to earn the point. Each task contributes 1/6 of the final score.

| Tasks passed | Score |
| --- | ---: |
| 6 of 6 | 100% |
| 5 of 6 | 83.3% |
| 4 of 6 | 66.7% |

Read a one-task difference cautiously. The score measures the six public reviews under the recorded conditions. It does not estimate the chance of getting an arbitrary program right. This track asks for structured answers. It does not measure compiler operation, manual proof writing, or long-running agent work.

## What is public

The task families on this board are Windows, Frames, Cursor, Cascade, Strided and Ring. The [local window exercise](../tracks/upgrade_windows/) and [frame reservation exercise](../tracks/multicaller/) demonstrate the method. The [25 local implementation exercises](../README.md#try-one-implementation-task) use a different verifier and denominator.

With the [Kaggle CLI](https://github.com/Kaggle/kaggle-cli) configured for read access, inspect the board without starting a model run.

```sh
kaggle benchmarks leaderboard devpratapsingh05/rattlebench-upgrade-review --show
```

## Comparing versions

Keep the published task identities, versions, prompts, scoring rules and budgets together. If a change affects the answers or points, give that comparison its own version and report it separately. Keep old results and label any regrade. [Check a planned roster](results.md) against the results before reporting a complete run.

For a new evaluation, reserve independent cases in advance. Report incomplete runs, infrastructure errors and repeated trials separately. Avoid tuning against held-out examples and then presenting them as a fresh evaluation.
