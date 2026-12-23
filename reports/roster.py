"""Check a sanitized release table against a frozen one-version-per-task manifest."""
from collections import defaultdict
from pathlib import Path

from tracks.contracts.repeats import fraction

from .inputs import fields, label, names, read, require


def _tasks(rows, *, observed):
    require(isinstance(rows, list), "expected a task list")
    groups = defaultdict(list)
    for i, row in enumerate(rows, 1):
        keys = {"slug", "version"}
        if observed:
            keys.update(("status", "outcomes"))
        fields(row, keys, f"row {i}")
        slug = label(row["slug"], "task slug")
        label(row["version"], "version")
        if observed:
            label(row["status"], "status")
            require(isinstance(row["outcomes"], dict), f"row {i}: expected an outcomes object")
            for config, value in row["outcomes"].items():
                label(config, "configuration")
                require(value is None or type(value) is bool,
                        f"row {i}: outcomes must be true, false or null")
        groups[slug].append(row)
    return groups


def _record(path):
    data, fingerprint = read(path, "rattlebench-observations/1")
    fields(data, {"schema", "revision", "rows"}, "observations")
    return label(data["revision"], "revision"), _tasks(data["rows"], observed=True), fingerprint


def _changes(before, after):
    """Diff only unique observations of the same task version. Never choose among duplicates."""
    changes, skipped = [], []
    for slug in sorted(before.keys() | after.keys()):
        old, new = before.get(slug, []), after.get(slug, [])
        if len(old) != 1 or len(new) != 1 or old[0]["version"] != new[0]["version"]:
            skipped.append(slug)
            continue
        left, right = old[0]["outcomes"], new[0]["outcomes"]
        for config in sorted(left.keys() & right.keys()):
            if left[config] != right[config]:
                changes.append({"slug": slug, "version": new[0]["version"], "configuration": config,
                                "before": left[config], "after": right[config]})
    return changes, skipped


def preflight(manifest: Path, observations: Path, original: Path | None = None) -> dict:
    spec, spec_hash = read(manifest, "rattlebench-roster/1")
    fields(spec, {"schema", "revision", "tasks", "configurations"}, "roster")
    revision = label(spec["revision"], "revision")
    configs = spec["configurations"]
    names(configs, "configuration")
    tasks = _tasks(spec["tasks"], observed=False)
    require(tasks, "empty roster")
    for slug, rows in tasks.items():
        require(len(rows) == 1, f"roster has duplicate task {slug}")
    observed, groups, fingerprint = _record(observations)
    issues = []
    report = {
        "schema": "rattlebench-roster-check/1", "revision": revision,
        "manifest_sha256": spec_hash, "record_sha256": fingerprint,
        "record": "original", "planned_tasks": len(tasks), "observed_rows": sum(map(len, groups.values())),
        "configurations": configs, "issues": issues,
    }
    if original is not None:
        require(not original.samefile(observations), "keep a regrade separate from the original record")
        source_revision, source, source_hash = _record(original)
        require(source_revision == observed, "original and regrade revisions differ")
        changes, skipped = _changes(source, groups)
        report.update(record="retrospective_regrade", original_sha256=source_hash,
                      changed_outcomes=changes, uncompared_tasks=skipped)
    if observed != revision:
        issues.append({"kind": "revision_mismatch", "expected": revision, "observed": observed})
    for slug in sorted(tasks.keys() - groups.keys()):
        issues.append({"kind": "missing_task", "slug": slug})
    for slug, rows in groups.items():
        if slug not in tasks:
            issues.append({"kind": "extra_task", "slug": slug})
        if len(rows) > 1:
            issues.append({"kind": "duplicate_task", "slug": slug,
                           "versions": [r["version"] for r in rows]})
            for config in configs:
                values = [r["outcomes"].get(config) for r in rows]
                if True in values and False in values:
                    issues.append({"kind": "conflicting_outcomes", "slug": slug,
                                   "configuration": config, "outcomes": values})
        for row in rows:
            unit = {"slug": slug, "version": row["version"]}
            if slug in tasks and row["version"] != tasks[slug][0]["version"]:
                issues.append({"kind": "version_mismatch", **unit, "expected": tasks[slug][0]["version"]})
            if row["status"] != "scored":
                issues.append({"kind": "unscored_task", **unit, "status": row["status"]})
            outcomes = row["outcomes"]
            for config in sorted(set(configs) | outcomes.keys()):
                if config not in configs:
                    problem = "extra_configuration"
                elif config not in outcomes:
                    problem = "missing_configuration"
                elif outcomes[config] is None:
                    problem = "unscored_outcome"
                else:
                    continue
                issues.append({"kind": problem, **unit, "configuration": config})
    report["complete"] = not issues
    if not issues:
        report["scores"] = {
            key: fraction(sum(rows[0]["outcomes"][key] for rows in groups.values()), len(tasks))
            for key in configs
        }
    return report
