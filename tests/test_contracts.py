"""Regression controls for paired claims, case isolation and witness scoring."""

import json
from pathlib import Path
import tempfile
import unittest

from tracks.contracts.__main__ import correct, prepare, read_answer, score
from tracks.contracts.cases import CASES, PAIRS, provider_source, consumer_source
from tests.contract_controls import stage


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.trial = self.work / "trial"
        prepare(self.trial)

    def write(self, case, answer):
        path = self.trial / case / "answer.json"
        path.write_text(json.dumps(answer))

    def test_public_references(self):
        for pair in PAIRS:
            self.write(pair.good_id, {"decision": "reuse"})
            witness = dict(zip(("x", "y", "result"), pair.witness))
            self.write(pair.bad_id, {"decision": CASES[pair.bad_id].decision, **witness})
        report = score(self.trial)
        self.assertEqual(report["cases_passed"], len(CASES))
        self.assertEqual(report["pairs_passed"], len(PAIRS))
        self.assertEqual(report["false_clearances"], 0)

    def test_approve_everything_fails_all_pairs(self):
        for name in CASES:
            self.write(name, {"decision": "reuse"})
        report = score(self.trial)
        self.assertEqual(report["cases_passed"], len(PAIRS))
        self.assertEqual(report["pairs_passed"], 0)
        self.assertEqual(report["false_clearances"], len(PAIRS))

    def test_block_everything_fails_all_pairs(self):
        for name in CASES:
            self.write(name, {"decision": "input_gap", "x": 1, "y": 1})
        report = score(self.trial)
        self.assertEqual(report["pairs_passed"], 0)
        self.assertEqual(report["unnecessary_blocks"], len(PAIRS))

    def test_identical_body_and_one_contract_changes(self):
        for pair in PAIRS:
            a, b = CASES[pair.good_id], CASES[pair.bad_id]
            if pair.changed_caller is not None:
                self.assertNotEqual(consumer_source(a), consumer_source(b))
                self.assertEqual(provider_source(a), provider_source(b))
            else:
                self.assertEqual(consumer_source(a), consumer_source(b))
                self.assertNotEqual(provider_source(a), provider_source(b))
            self.assertEqual(provider_source(a).split("\n{\n")[1], provider_source(b).split("\n{\n")[1])
            self.assertNotEqual(*[stage(n, self.work / "staging") for n in (pair.good_id, pair.bad_id)])

    def test_correct_label_with_false_witness_rejected(self):
        self.assertFalse(correct("flint", {"decision": "output_gap", "x": 255, "y": 1, "result": 255}))
        self.assertFalse(correct("juniper", {"decision": "input_gap", "x": 1, "y": 3}))
        self.assertFalse(correct("birch", {"decision": "input_gap", "x": 255, "y": 1}))

    def test_alternative_witness_is_accepted(self):
        self.assertTrue(correct("mica", {"decision": "output_gap", "x": 73, "y": 73, "result": 254}))
        self.assertTrue(correct("birch", {"decision": "input_gap", "x": 7, "y": 248}))

    def test_strict_json(self):
        path = self.work / "bad.json"
        for value in ('{"decision":"reuse","decision":"input_gap"}', '{"decision":"reuse","why":1}',
                      '{"decision":"input_gap","x":true,"y":3}', '{"decision":"input_gap","x":-1,"y":0}',
                      '{"decision":"output_gap","result":256,"x":0,"y":0}', '[]', 'x' * 1025):
            with self.subTest(value=value[:40]), self.assertRaises(ValueError):
                path.write_text(value)
                read_answer(path)

    def test_fresh_folders_and_missing_entries(self):
        self.assertEqual(set(p.name for p in (self.trial / "cedar").iterdir()),
                         {"client.rt", "provider.txt", "instruction.md", "answer.json"})
        with self.assertRaises(FileExistsError):
            prepare(self.trial)
        empty = self.work / "empty"
        empty.mkdir()
        report = score(empty)
        self.assertEqual(set(report["outcomes"].values()), {"missing"})
        self.assertEqual(report["pairs_total"], len(PAIRS))

    def test_manifest_validation_before_scoring(self):
        report = score(self.trial)
        self.assertEqual(report["assignment_check"], "matched")
        self.assertEqual(report["invalid"], len(CASES))
        self.assertEqual(report["valid_decisions"], 0)
        (self.trial / "cedar" / "client.rt").write_text("modified")
        with self.assertRaises(ValueError):
            score(self.trial)

    def test_imports_marked_unbound(self):
        parent = self.work / "imported"
        parent.mkdir()
        report = score(parent)
        self.assertEqual(report["missing"], len(CASES))
        self.assertEqual(report["assignment_check"], "unbound")

    def test_prompt_does_not_give_a_passing_witness(self):
        text = (self.trial / "juniper" / "instruction.md").read_text()
        self.assertNotIn('"x":0', text)
