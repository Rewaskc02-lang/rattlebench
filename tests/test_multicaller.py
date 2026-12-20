"""Controls for the atomic release-review score and immutable assignment."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tracks.multicaller.__main__ import main
from tracks.multicaller.pair import prepare_pair, score_pair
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


class MatchedReleaseTests(unittest.TestCase):
    def setUp(self):
        self.trial = Path(tempfile.mkdtemp()) / "pair"
        prepare_pair(self.trial)
        self.manifest = self.trial / ".pair.json"
        self.data = json.loads(self.manifest.read_text())
        self.folders = {version: self.trial / alias
                        for alias, version in self.data["assignments"].items()}

    def submit(self, version, answer):
        (self.folders[version] / "answer.json").write_text(json.dumps(answer))

    def test_only_release_contract_differs(self):
        self.assertEqual(set(self.folders), {"new", "alternate"})
        for folder in self.folders.values():
            self.assertRegex(folder.name, r"^[0-9a-f]{16}$")
            self.assertEqual(json.loads((folder / "answer.json").read_text()), {"repairs": {}})
            self.assertEqual({p.name for p in folder.iterdir()},
                             {"instruction.md", "provider-old.txt", "provider-new.txt",
                              "clients", "answer.json"})
        first, second = self.folders["new"], self.folders["alternate"]
        different = {p.name for p in first.rglob("*") if p.is_file() and
                     p.read_bytes() != (second / p.relative_to(first)).read_bytes()}
        self.assertEqual(different, {"provider-new.txt"})
        with self.assertRaises(FileExistsError):
            prepare_pair(self.trial)

    def test_maximum_parity_shortcut_fails_the_pair(self):
        # A policy that ignores the provider entirely wins the original assignment.
        edits = {}
        for name, client in CLIENTS.items():
            total = client.max_x + client.max_y
            if total % 2 == 0:
                witness = {"x": client.max_x, "y": client.max_y}
                if not client.slack:
                    witness["result"] = total + 1
                edits[name] = {"threshold": total, "witness": witness}
        for version in self.folders:
            self.submit(version, {"repairs": edits})
        result = score_pair(self.trial)
        self.assertEqual(result["releases_passed"], 1)
        self.assertEqual(result["score"], 0)
        self.assertEqual(result["results"][self.folders["new"].name]["score"], 1)
        alt = result["results"][self.folders["alternate"].name]
        self.assertEqual(alt["score"], 0)
        self.assertEqual(alt["missed"], ["preview"])
        self.assertEqual(alt["unnecessary_edits"], ["bulk"])
        self.assertEqual(alt["clients"]["receipt"]["unresolved"], 2)

    def test_alternate_uses_all_valid_witnesses(self):
        answer = reference_answer("alternate")
        answer["repairs"]["receipt"]["witness"] = {"x": 97, "y": 102, "result": 200}
        result = evaluate(answer["repairs"], "alternate")
        self.assertEqual(result["score"], 1)
        self.assertEqual(result["clients"]["receipt"]["broken_before"], 3)
        self.assertEqual(result["clients"]["preview"]["broken_before"], 1)

    def test_reject_duplicate_release_and_invalid_paths(self):
        for assignments in ({"0"*16: "new", "1"*16: "new"}, {"../x": "new", "1"*16: "alternate"}):
            self.data["assignments"] = assignments
            self.manifest.write_text(json.dumps(self.data))
            with self.assertRaises(ValueError):
                score_pair(self.trial)

    def test_reject_replaced_release_and_missing_manifest(self):
        with self.assertRaises(ValueError):
            score_pair(self.trial.parent)
        (self.folders["alternate"] / "provider-new.txt").write_text(
            (self.folders["new"] / "provider-new.txt").read_text())
        with self.assertRaises(ValueError):
            score_pair(self.trial)

    def test_alternate_answers_are_release_specific(self):
        for version in self.folders:
            self.submit(version, reference_answer("alternate"))
        report = score_pair(self.trial)
        self.assertEqual(report["releases_passed"], 1)
        self.assertEqual(report["score"], 0)

    def test_score_pair_command(self):
        for version in self.folders:
            self.submit(version, reference_answer(version))
        for raw, status in ((None, 0), ("{", 1)):
            if raw:
                (self.folders["alternate"] / "answer.json").write_text(raw)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["score-pair", str(self.trial), "--json"]), status)
            report = json.loads(out.getvalue())
            self.assertEqual(report["schema"], "rattlebench-multicaller-pair/1")
            self.assertEqual(report["score"], int(status == 0))
            self.assertEqual(report["releases_total"], 2)
