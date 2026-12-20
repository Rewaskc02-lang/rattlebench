"""Extract a small, conservative summary from Rattle's human-readable output."""

import re


GOAL = re.compile(r"^[ \t]+goal ([^\s,]+), line (\d+)\s*:\s*(.*)$", re.MULTILINE)
ARGUMENT = re.compile(r"`known\.args\.([a-z][a-z0-9_]*)` = `([0-9]+)`")


def open_goals(log: str) -> list[dict]:
    """Preserve printed argument values. They may be partial, not actual test inputs."""
    matches = list(GOAL.finditer(log))
    goals = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(log)
        facts = log[match.end():end]
        values = {}
        for line in facts.splitlines():
            if "hypotheses hold" in line or "goal fails" in line:
                values.update(ARGUMENT.findall(line))
        goals.append({
            "name": match[1],
            "line": int(match[2]),
            "statement": match[3].split(" where ", 1)[0].strip(),
            "reported_arguments": values,
        })
    return goals
