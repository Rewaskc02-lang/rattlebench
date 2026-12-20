# SPDX-License-Identifier: Apache-2.0
import unittest

import contextlib
import io
import json
from pathlib import Path
import tempfile

from tracks.contracts import repeats as s
from tracks.contracts.__main__ import prepare
from tracks.contracts.cases import CASES, PAIRS


class TestRepeats(unittest.TestCase):
    def test_worked_example(self):
        bits = ["111"] * 33 + ["110","101","011"] * 7 + ["100","010","001"] * 13 + ["000"] * 7
        rounds = [{str(i): row[j] == "1" for i, row in enumerate(bits)} for j in range(3)]
        report = s.metrics(rounds)
        self.assertEqual(report["first_round"], s.fraction(60, 100))
        self.assertEqual(report["pass@1"], s.fraction(180, 300))
        self.assertEqual(report["pass@3"], s.fraction(93, 100))
        self.assertEqual(report["pass^3"], s.fraction(33, 100))

    def test_first_round_can_differ(self):
        score = s.metrics([{"a": False, "b": False}, {"a": True, "b": False}])
        self.assertEqual(score["first_round"]["percent"], 0)
        self.assertEqual(score["pass@1"]["percent"], 25)
        self.assertEqual(score["pass@2"]["percent"], 50)
        self.assertEqual(score["pass^2"]["percent"], 0)

    def test_order_irrelevant_for_set_of_tasks(self):
        r = s.metrics([{"a": True, "b": False}, {"b": True, "a": False}])
        self.assertEqual(r["pass^2"]["passed"], 0)
        self.assertEqual(r["pass@2"]["passed"], 2)

    def test_invalid(self):
        for rows in ([], [{}], [{"a":True}, {"b":False}], [{"a":1}], [{"a":None}]):
            with self.assertRaises(ValueError):
                s.metrics(rows)

    def test_no_pooling_between_sibling_cases(self):
        root = Path(tempfile.mkdtemp())
        rounds = []
        for variant in ("good", "bad", "both"):
            folder = root / variant
            prepare(folder)
            for pair in PAIRS:
                if variant in ("good", "both"):
                    (folder / pair.good_id / "answer.json").write_text('{"decision":"reuse"}')
                if variant in ("bad", "both"):
                    witness = dict(zip(("x", "y", "result"), pair.witness))
                    answer = {"decision": CASES[pair.bad_id].decision, **witness}
                    (folder / pair.bad_id / "answer.json").write_text(json.dumps(answer))
            rounds.append(folder)
        n = len(PAIRS)
        partial = s.summarize(rounds[:2])
        self.assertEqual([r["cases_passed"] for r in partial["case_diagnostics"]], [n, n])
        self.assertEqual(partial["pass@2"], s.fraction(0, n))
        combined = s.summarize(rounds)
        self.assertEqual(combined["pass@1"], s.fraction(n, 3*n))
        self.assertEqual(combined["pass@3"], s.fraction(n, n))
        self.assertEqual(combined["pass^3"], s.fraction(0, n))
        self.assertEqual(combined["assignment_check"], "matched")
        with self.assertRaisesRegex(ValueError, "more than once"):
            s.summarize([rounds[1], rounds[1]])
        with self.assertRaisesRegex(ValueError, "manifest"):
            s.summarize([root])
        file = rounds[1] / PAIRS[0].bad_id / "client.rt"
        with file.open("a") as f:
            f.write("// changed\n")
        with self.assertRaisesRegex(ValueError, "changed"):
            s.summarize(rounds)

    def test_blank_trial_is_kept_in_denominator(self):
        folder = Path(tempfile.mkdtemp()) / "answers"
        prepare(folder)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.main([str(folder)])
        report = json.loads(out.getvalue())
        self.assertEqual(report["pass@1"], s.fraction(0, len(PAIRS)))
        self.assertEqual(report["case_diagnostics"][0]["invalid"], len(CASES))
        self.assertNotIn("pass@2", report)
