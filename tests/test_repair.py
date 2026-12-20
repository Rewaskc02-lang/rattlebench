"""Policy and isolation tests for the AnTT proof repair pilot."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rattlebench.engine import InvalidAnswer, ROOT, Verdict
from tracks.repair.__main__ import expression, grade, main, stage, start


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.attempt = self.root / "attempt"
        start("earliest", self.attempt)
        self.answer = self.attempt / "answer.antt"
        self.reference = ROOT / "tests/repair/earliest.antt"

    def test_new_attempt_does_not_include_or_overwrite_answer(self):
        self.assertEqual(expression(self.answer), "refl")
        self.assertIn("elim", expression(self.reference))
        with self.assertRaises(FileExistsError):
            start("earliest", self.attempt)

    def test_cannot_submit_modules_assumptions_or_holes(self):
        for invalid in ("", "?", "refl }", "refl --", "axiom foo", "pub from x use y",
                        "elim known.if-first-second.branch [ inl axiom ↦ refl ]", "a" * 2049):
            with self.subTest(invalid=invalid), self.assertRaises(InvalidAnswer):
                self.answer.write_text(invalid)
                expression(self.answer)

    def test_staging_ignores_local_program_and_contract_edits(self):
        work = self.root / "build"
        for file in ("program.rt", "goal.antt", "spec.antt"):
            (self.attempt / file).write_text("tampered")
        target = stage("earliest", expression(self.answer), work)
        self.assertNotEqual(target, stage("earliest", expression(self.reference), work))
        package = work / target[2:].split(":")[0]
        self.assertIn("#[total]", (package / "src/lib.rt").read_text())
        self.assertIn("earlier", (package / "specs/Lib.antt").read_text())
        self.assertIn("λ known. refl", (package / "proofs/Lib.antt").read_text())

    @patch("tracks.repair.__main__.build_target", return_value=Verdict("error", "network failure"))
    def test_setup_failure_is_not_a_rejected_proof(self, build):
        result = grade("earliest", self.answer, self.root / "work")
        self.assertEqual(result.status, "error")

    @patch("tracks.repair.__main__.grade", return_value=Verdict("verified", ""))
    def test_separate_scoring_schema(self, grader):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["verify", "earliest", str(self.reference), "--json"]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["schema"], "rattlebench-repair/1")
        self.assertEqual(report["status"], "verified")
        self.assertNotIn("total", report)
