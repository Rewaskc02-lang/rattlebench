"""Controls for the atomic release-review score and immutable assignment."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tracks.multicaller.__main__ import main
from tracks.multicaller.family import CLIENTS, RELEASES, client_source, provider_source, reference_answer
from tracks.multicaller.grading import coverage, decode, evaluate, prepare, score


class ReservationTests(unittest.TestCase):
    def test_positive_control_and_full_domain_counts(self):
        report = evaluate(reference_answer()["repairs"])
        self.assertEqual(report["score"], 1)
        self.assertEqual(
            {name: (row["inputs"], row["broken_before"]) for name, row in report["clients"].items()},
            {"preview": (10100, 0), "pooled": (16000, 0), "receipt": (10197, 1), "bulk": (16125, 1)},
        )
        for entry in report["clients"].values():
            self.assertEqual((entry["unresolved"], entry["unnecessary_bypasses"]), (0, 0))

    def test_all_valid_inputs_work_on_old_release(self):
        for client in CLIENTS.values():
            self.assertEqual(coverage(client, RELEASES["old"], None).broken, 0)

    def test_same_body_and_correct_boundary_semantics(self):
        self.assertEqual(provider_source("old").split("\n{")[1], provider_source("new").split("\n{")[1])
        current = RELEASES["new"]
        self.assertEqual(list(current.outputs(99, 100)), [199])
        self.assertEqual(list(current.outputs(100, 100)), [200, 201])
        self.assertEqual(list(current.outputs(124, 127)), [251, 252])
        self.assertFalse(current.accepts(125, 127))
        with self.assertRaises(ValueError):
            current.outputs(125, 127)

    def test_no_change_and_partial_patch_fail(self):
        self.assertEqual(evaluate({})["missed"], ["bulk", "receipt"])
        patches = reference_answer()["repairs"]
        self.assertEqual(evaluate({"bulk": patches["bulk"]})["score"], 0)

    def test_unneeded_edit_alone_fails_even_if_unreachable(self):
        patches = reference_answer()["repairs"]
        patches["preview"] = {"threshold": 255, "witness": {"x": 0, "y": 0}}
        report = evaluate(patches)
        self.assertEqual(report["score"], 0)
        self.assertEqual(report["unnecessary_edits"], ["preview"])

    def test_wrong_witnesses_fail_even_with_valid_repair(self):
        for name, witness in (
            ("receipt", {"x": 98, "y": 102}),
            ("receipt", {"x": 98, "y": 102, "result": 200}),
            ("receipt", {"x": 98, "y": 102, "result": 202}),
            ("receipt", {"x": 100, "y": 100, "result": 201}),
            ("bulk", {"x": 128, "y": 124, "result": 252}),
            ("bulk", {"x": 127, "y": 124}),
        ):
            with self.subTest(name=name, witness=witness):
                patches = reference_answer()["repairs"]
                patches[name]["witness"] = witness
                report = evaluate(patches)
                self.assertEqual(report["score"], 0)
                self.assertEqual(report["clients"][name]["status"], "invalid_witness")

    def test_both_sides_of_each_cutoff_and_blanket_bypass(self):
        for name in ("bulk", "receipt"):
            for delta, expected in ((-1, "overbroad_repair"), (1, "incomplete_repair"),
                                    (None, "overbroad_repair")):
                with self.subTest(name=name, delta=delta):
                    patches = reference_answer()["repairs"]
                    old = patches[name]["threshold"]
                    patches[name]["threshold"] = old + delta if delta else 0
                    report = evaluate(patches)
                    self.assertEqual(report["score"], 0)
                    self.assertEqual(report["clients"][name]["status"], expected)

    def test_renderer_patches_the_body_alone(self):
        for name, patch in reference_answer()["repairs"].items():
            threshold = patch["threshold"]
            original = client_source(name)
            repaired = client_source(name, threshold)
            self.assertEqual(original.split("\n{")[0], repaired.split("\n{")[0])
            self.assertIn(f"if x + y >= {threshold} {{ x + y }} else {{ reserve(x, y) }}", repaired)
        with self.assertRaises(ValueError):
            client_source("receipt", True)


class InputTests(unittest.TestCase):
    def setUp(self):
        self.trial = Path(tempfile.mkdtemp()) / "assignment"
        prepare(self.trial)
        self.answer = self.trial / "answer.json"

    def test_assignment_has_no_key_and_never_overwrites(self):
        self.assertEqual(json.loads(self.answer.read_text()), {"repairs": {}})
        self.assertEqual(
            {p.relative_to(self.trial).as_posix() for p in self.trial.rglob("*") if p.is_file()},
            {"provider-old.txt", "provider-new.txt", "answer.json", "instruction.md",
             *(f"clients/{name}.rt" for name in CLIENTS)},
        )
        with self.assertRaises(FileExistsError):
            prepare(self.trial)

    def test_strict_schema_and_types(self):
        for raw in (b'{"repairs":{"preview":null}}', b'{"repairs":{},"repairs":{}}',
                    b'{"repairs":{"unknown":{}}}', b'{"repairs":{},"code":"1+1"}',
                    b'{"repairs":{"bulk":{"threshold":252,"witness":{"x":128,"x":0,"y":124}}}}',
                    b" " * 4097, b"\xff", b"null", b"[]"):
            with self.subTest(input=raw[:64]), self.assertRaises(ValueError):
                decode(raw)
        for value in (True, -1, 256, 1.0, "200", None, [], {}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                data = reference_answer()
                data["repairs"]["receipt"]["threshold"] = value
                decode(json.dumps(data).encode())

    def test_frozen_change_is_a_grading_error(self):
        self.answer.write_text(json.dumps(reference_answer()))
        (self.trial / "clients" / "pooled.rt").write_text("altered")
        with self.assertRaises(ValueError):
            score(self.trial)

    def test_cli_json_and_exit_codes(self):
        for value, exit_code, label in (("{}", 1, "invalid"), ('{"repairs":{}}', 1, "fail"),
                                        (json.dumps(reference_answer()), 0, "pass")):
            self.answer.write_text(value)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["score", str(self.trial), "--json"]), exit_code)
            report = json.loads(out.getvalue())
            self.assertEqual(report["schema"], "rattlebench-multicaller/1")
            self.assertEqual(report["status"], label)
            self.assertEqual(report["score"], int(exit_code == 0))

    def test_symlink_assignment_rejected(self):
        alias = self.trial.parent / "linked"
        alias.symlink_to(self.trial, target_is_directory=True)
        with self.assertRaises(ValueError):
            score(alias)
