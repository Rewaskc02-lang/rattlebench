import json
from pathlib import Path
import tempfile
import unittest

from rattlebench.comparison import compare


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp())
        self.left = folder / "A.json"
        self.right = folder / "B.json"
        self.base = {
            "schema": "rattlebench/1", "total": 4, "verified": 2,
            "benchmark_sha256": "0" * 64, "compiler_sha256": "1" * 64,
            "results": [
                {"task": "headroom", "status": "verified"},
                {"task": "distance", "status": "verified"},
                {"task": "median", "status": "missing"},
                {"task": "clamp", "status": "unproved"},
            ],
        }
        self.left.write_text(json.dumps(self.base))

    def test_equal_scores_can_hide_different_strengths(self):
        self.base["results"][0]["status"] = "invalid"
        self.base["results"][2]["status"] = "verified"
        self.base["results"].reverse()
        self.right.write_text(json.dumps(self.base))
        report = compare(self.left, self.right)
        self.assertEqual(report["tasks"], {
            "both": ["distance"], "left_only": ["headroom"],
            "right_only": ["median"], "neither": ["clamp"],
        })
        self.assertEqual(report["left"]["verified"], report["right"]["verified"])

    def test_reject_mismatched_or_incomplete_metadata(self):
        for change in ({"benchmark_sha256": "f" * 64}, {"compiler_sha256": "a" * 64},
                       {"compiler_sha256": None}, {"schema": "v0"}, {"verified": 4},
                       {"total": 1}, {"results": []}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.right.write_text(json.dumps(self.base | change))
                compare(self.left, self.right)

    def test_reject_incompatible_rows(self):
        for change in ({"task": "headroom"}, {"task": "advance"}, {"status": "error"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rows = self.base["results"].copy()
                rows[3] = rows[3] | change
                self.right.write_text(json.dumps(self.base | {"results": rows}))
                compare(self.left, self.right)
