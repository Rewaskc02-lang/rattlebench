"""Exercise the exported shell entry points without Docker, a compiler or a model."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

from integrations.harbor.contracts import IMAGE
from integrations.harbor.upgrade_grade import grade
from integrations.harbor.upgrades import export_upgrades, main, score_round
from rattlebench.engine import ROOT
from tracks.multicaller import family as frame_model, grading as frames
from tracks.upgrade_windows import assignment as windows, family as window_model


def cases():
    for label, source, model in (("frames", frames, frame_model), ("windows", windows, window_model)):
        for version in ("new", "alternate"):
            name = f"upgrade-{source.fingerprint(version)[:16]}"
            yield name, label, source, model, version


def contents(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class UpgradeHarborTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="harbor-upgrades-"))
        cls.export = cls.base / "tasks"
        export_upgrades(cls.export)

    def test_fresh_deterministic_exports(self):
        other = self.base / "repeat"
        self.assertEqual(export_upgrades(other), 4)
        self.assertEqual({p.name for p in other.iterdir()}, {name for name, *_ in cases()})
        with self.assertRaises(FileExistsError):
            export_upgrades(other)
        self.assertEqual(contents(other), contents(self.export))

    def test_only_one_assignment_in_each_agent_context(self):
        for name, _, source, _, version in cases():
            with self.subTest(name=name):
                task = self.export / name
                for file in ("LICENSE", "NOTICE"):
                    self.assertEqual((task / file).read_bytes(), (ROOT / file).read_bytes())
                data = tomllib.loads((task / "task.toml").read_text())
                self.assertEqual(data["task"]["name"], f"rattle-stack/{name}")
                self.assertEqual(data["artifacts"], ["/app/answer.json"])
                self.assertEqual(data["verifier"]["environment_mode"], "separate")
                self.assertEqual(data["verifier"]["environment"]["network_mode"], "no-network")
                files = contents(task / "environment")
                self.assertRegex(IMAGE, r"@sha256:[0-9a-f]{64}$")
                self.assertEqual(files.pop("Dockerfile").decode().splitlines(), [
                    f"FROM {IMAGE}", "WORKDIR /app",
                    "COPY answer.json provider-old.txt provider-new.txt /app/",
                    "COPY clients/ /app/clients/",
                ])
                self.assertEqual((task / "tests/Dockerfile").read_text().splitlines()[0], f"FROM {IMAGE}")
                files["instruction.md"] = (task / "instruction.md").read_bytes()
                self.assertEqual(files, {p: s.encode() for p, s in source.assignment(version).items()})
                self.assertEqual(json.loads(files["answer.json"]), {"repairs": {}})
                for script in ("solution/solve.sh", "tests/test.sh"):
                    self.assertTrue((task / script).stat().st_mode & 0o111)

    def run_verifier(self, task, trial, *, broken=False):
        # Substitute local mount paths and interpreter, preserving isolation flags.
        tests = task / "tests"
        local = trial / "tests"
        skip = ["grade.py", "release"] if broken else ["grade.py"]
        shutil.copytree(tests, local, ignore=shutil.ignore_patterns(*skip))
        entry = (tests / "grade.py").read_text()
        (local / "grade.py").write_text(entry.replace("/app/", "").replace("/logs/verifier/", ""))
        (trial / "json.py").write_text("raise RuntimeError('imported agent code')")
        script = (tests / "test.sh").read_text().replace("/tests/", "tests/")
        script = script.replace("python3", shlex.quote(sys.executable))
        result = subprocess.run(["sh", "-c", script], cwd=trial, capture_output=True, timeout=15)
        reward = trial / "reward.txt"
        if broken:
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(reward.exists())
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return reward.read_text()

    def test_oracle_no_action_missing_and_copied_answers(self):
        for name, _, _, model, version in cases():
            task = self.export / name
            other = "alternate" if version == "new" else "new"
            for kind in ("oracle", "no-action", "missing", "copied", "broken"):
                with self.subTest(name=name, kind=kind):
                    trial = Path(tempfile.mkdtemp(dir=self.base))
                    answer = trial / "answer.json"
                    if kind == "oracle":
                        script = (task / "solution/solve.sh").read_text().replace("/app/", "")
                        subprocess.run(["sh", "-c", script], cwd=trial, check=True, timeout=15)
                        self.assertEqual(json.loads(answer.read_bytes()), model.reference_answer(version))
                    elif kind == "copied":
                        answer.write_text(json.dumps(model.reference_answer(other)))
                    elif kind != "missing":
                        shutil.copyfile(task / "environment/answer.json", answer)
                    reward = self.run_verifier(task, trial, broken=kind == "broken")
                    if kind != "broken":
                        self.assertEqual(reward, "1\n" if kind == "oracle" else "0\n")

    def test_invalid_artifacts_are_never_followed_or_executed(self):
        trial = Path(tempfile.mkdtemp(dir=self.base))
        valid = trial / "valid"
        valid.write_text(json.dumps(frame_model.reference_answer()))
        (trial / "symlink").symlink_to(valid)
        os.link(valid, trial / "hardlink")
        (trial / "directory").mkdir()
        if hasattr(os, "mkfifo"):
            os.mkfifo(trial / "pipe")
        for i, raw in enumerate((b"\xff", b" " * 4097, b"[" * 1500 + b"]" * 1500,
                                 b'{"repairs":{},"repairs":{}}')):
            (trial / str(i)).write_bytes(raw)
        for path in trial.iterdir():
            with self.subTest(path=path.name):
                row = grade(path, frames, "new")
                self.assertEqual((row["status"], row["score"]), ("invalid", 0))

    def test_round_scores_both_families_independently(self):
        for failed_family in (None, "frames", "windows"):
            run = Path(tempfile.mkdtemp(dir=self.base))
            for name, family, _, model, version in cases():
                folder = run / name
                folder.mkdir()
                answer = model.reference_answer("new" if family == failed_family else version)
                (folder / "answer.json").write_text(json.dumps(answer))
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["--score", str(run)]), int(failed_family is not None))
            report = json.loads(output.getvalue())
            self.assertEqual(report["schema"], "rattlebench-harbor-upgrades/1")
            self.assertEqual(set(report), {"schema", "families"})
            self.assertEqual(set(report["families"]), {"frames", "windows"})
            for family, row in report["families"].items():
                passed = int(family != failed_family)
                self.assertEqual(row["pair_score"], passed)
                self.assertEqual((row["releases_passed"], row["releases_total"]), (1 + passed, 2))
                self.assertEqual(sum(r["score"] for r in row["results"].values()), 1 + passed)

    def test_reject_wrong_round_layout_and_count_missing_submissions(self):
        run = Path(tempfile.mkdtemp(dir=self.base))
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            main(["--score", str(run)])
        self.assertEqual(error.exception.code, 2)
        for name, *_ in cases():
            (run / name).mkdir()
        for row in score_round(run)["families"].values():
            self.assertEqual((row["releases_passed"], row["pair_score"]), (0, 0))
        linked = self.base / "linked"
        linked.symlink_to(run, target_is_directory=True)
        with self.assertRaises(ValueError):
            score_round(linked)
        (run / name / "extra.json").write_text("{}")
        with self.assertRaises(ValueError):
            score_round(run)
