"""Smoke-test all isolated JSON verifier entry points using only fixtures."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

from integrations.harbor.contracts import export_review
from tracks.contracts.cases import CASES


class ReviewHarborTests(unittest.TestCase):
    def test_all_exports(self):
        out = Path(tempfile.mkdtemp()) / "cases"
        export_review(out)
        self.assertEqual({p.name for p in out.iterdir()}, set(CASES))
        for name in CASES:
            with self.subTest(name=name):
                folder = out / name
                for file in ("LICENSE", "NOTICE"):
                    root = Path(__file__).resolve().parents[1]
                    self.assertEqual((folder / file).read_bytes(), (root / file).read_bytes())
                data = tomllib.loads((folder / "task.toml").read_text())
                self.assertEqual(data["artifacts"], ["/app/answer.json"])
                self.assertEqual(data["verifier"]["environment"]["network_mode"], "no-network")
                self.assertEqual(data["verifier"]["environment_mode"], "separate")
                agent = folder / "environment"
                self.assertEqual({p.name for p in agent.iterdir()},
                                 {"Dockerfile", "provider.txt", "client.rt", "answer.json"})
                self.assertEqual(json.loads((agent / "answer.json").read_text()), {})
                # Only the test paths change. Run the generated oracle and grader with
                # no user-site or source checkout on the verifier's module search path.
                tests = folder / "tests"
                entry = tests / "grade-local.py"
                entry.write_text((tests / "grade.py").read_text().replace(
                    "/app/answer.json", "answer.json").replace("/logs/verifier/", ""))
                oracle = (folder / "solution/solve.sh").read_text().replace("/app/", "")
                for kind, reward in (("oracle", "1"), ("blank", "0")):
                    trial = folder / kind
                    trial.mkdir()
                    if kind == "oracle":
                        subprocess.run(["sh", "-c", oracle], cwd=trial, check=True)
                    else:
                        (trial / "answer.json").write_text("{}")
                    subprocess.run([sys.executable, "-I", str(entry)], cwd=trial, check=True)
                    self.assertEqual((trial / "reward.txt").read_text().strip(), reward)
