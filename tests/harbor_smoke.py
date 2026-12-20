"""Run the exported verifier in isolation using only trusted benchmark fixtures."""

from pathlib import Path
import subprocess
import sys
import tempfile

from integrations.harbor.__main__ import export
from rattlebench.engine import MARKER, ROOT, starter


def main() -> None:
    trial = Path(tempfile.mkdtemp())
    task = "headroom"
    export(trial / "bundle", task=task)
    bundle = trial / "bundle" / task
    harness = bundle / "tests"
    # Run the same oracle body in a fresh directory instead of Harbor's /app.
    script = (bundle / "solution/solve.sh").read_text().replace("/app/solution.rt", "solution.rt")
    subprocess.run(["bash", "-c", script], cwd=trial, check=True)
    wrong = (ROOT / "tests/cases" / task / "bad.rt").read_text().strip()
    (trial / "wrong.rt").write_text(starter(task).replace(MARKER, "    " + wrong))
    # Isolated mode ensures that imports resolve to the exported verifier files.
    program = """
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from grade import grade
work = Path(sys.argv[2])
for name, expected in [('solution.rt', 1), ('wrong.rt', 0)]:
    actual = grade(Path(name), 'headroom', work)
    if actual != expected:
        raise RuntimeError(f'{name}: expected reward {expected}, received {actual}')
    print(f'{name}: reward {actual}')
"""
    subprocess.run(
        [sys.executable, "-I", "-c", program, str(harness), str(ROOT / ".rattlebench")],
        cwd=trial, check=True,
    )


if __name__ == "__main__":
    main()
