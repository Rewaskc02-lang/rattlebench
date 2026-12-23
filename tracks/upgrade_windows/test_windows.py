"""Offline controls for translated windows, pair isolation and native fixtures."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from . import assignment, audit, grading, native
from .__main__ import main
from .family import READERS, RELEASES, VERSIONS, client_source, provider_source, reference_answer


def proposal(version="new"):
    return reference_answer(version)["repairs"]


class WindowTests(unittest.TestCase):
    def test_contract_boundaries_and_constant_body(self):
        for version, start, last in (("new", 93, 248), ("alternate", 94, 247)):
            outputs = RELEASES[version].outputs
            self.assertEqual(list(outputs(start - 1)), [start - 1])
            self.assertEqual(list(outputs(start)), list(range(start, start + 4)))
            self.assertEqual(list(outputs(191)), [191, 192, 193, 194])
            self.assertEqual(list(outputs(192)), [192])
            self.assertEqual(list(outputs(last)), [last])
            self.assertEqual(list(outputs(last + 1)), [])
            self.assertEqual(provider_source(version).split("\n{")[1],
                             provider_source("old").split("\n{")[1])

    def test_independent_audit_and_expected_breakdown(self):
        report = audit.controls()
        for version, row in report["releases"].items():
            self.assertEqual((row["inputs"], row["broken"]), (880, 13))
            self.assertEqual((row["singleton_guards"], row["witness_checks"]), (1280, 226160))
            observed = {n: (c["input_gaps"], c["output_gaps"]) for n, c in row["clients"].items()}
            shared = {"markers": (0, 0), "samples": (0, 5)}
            expected = ({"archive": (0, 0), "captions": (0, 1), "timeline": (3, 4)}
                        if version == "new" else
                        {"archive": (1, 0), "captions": (0, 0), "timeline": (4, 3)})
            self.assertEqual(observed, shared | expected)
            copied = row["policies"]["copied"]
            self.assertEqual((copied["unresolved"], copied["unnecessary_bypasses"]), (2, 2))
            self.assertEqual({n for n, p in row["policies"].items() if p["score"]},
                             {"independent", "reviewed"})

    def test_timeline_interval_is_required_even_with_both_witnesses(self):
        for version in VERSIONS:
            files = assignment.assignment(version)
            spec = audit.parse_reader(files["clients/timeline.rt"])
            outputs = audit.parse_provider(files["provider-new.txt"])
            check = audit.omitted_interval(version, spec, outputs)
            self.assertEqual(check["omitted"], {
                "score": 0, "status": "incomplete_repair", "unnecessary_bypasses": [],
                "unresolved": [{"record": 37, "lane": 3, "offset": 190},
                               {"record": 37, "lane": 4, "offset": 191}],
            })
            self.assertEqual(check["restored"], {
                "score": 1, "status": "repaired", "unnecessary_bypasses": [], "unresolved": [],
            })
            self.assertEqual(check["extended"], {
                "score": 0, "status": "overbroad_repair", "unresolved": [],
                "unnecessary_bypasses": [{"record": 38, "lane": 0, "offset": 192}],
            })

    def test_unreachable_window_endpoint_does_not_prove_the_window_safe(self):
        for version, count in (("new", 12), ("alternate", 11)):
            files = assignment.assignment(version)
            readers = {name: audit.parse_reader(files[f"clients/{name}.rt"]) for name in READERS}
            edits, probes = audit.endpoint_only(readers, files["provider-new.txt"])
            self.assertEqual(probes, count)
            self.assertEqual(edits["samples"]["ranges"], [[175, 177]])
            report = grading.evaluate(edits, version)
            self.assertEqual(report["score"], 0)
            self.assertEqual(report["clients"]["samples"]["unresolved"], 2)
            self.assertEqual(report["clients"]["samples"]["status"], "incomplete_repair")
            # A full interval including the unreachable 119 works as well.
            edits["samples"]["ranges"].append([117, 119])
            self.assertEqual(grading.evaluate(edits, version)["score"], 1)

    def test_audit_catches_spec_code_and_grader_disagreement(self):
        with self.assertRaises(ValueError):
            audit.parse_reader(client_source("markers").replace("position < 128", "position < 127"))
        with self.assertRaises(ValueError):
            audit.parse_provider(RELEASES["new"].contract().replace("≤ result", "< result") + ";")
        with patch.object(grading, "valid_witness", return_value=True):
            with self.assertRaisesRegex(ValueError, "output witness mismatch"):
                audit.audit("new")

    def test_equivalent_intervals_other_witnesses_and_witness_order(self):
        for version in VERSIONS:
            edits = proposal(version)
            # 119 and 120 are holes. Splitting and overlapping spans are immaterial.
            edits["samples"] = {
                "ranges": [[175, 177], [117, 118], [118, 120]],
                "witnesses": [{"record": 29, "lane": 2, "offset": 177, "result": 180}],
            }
            edits["timeline"]["witnesses"] = [
                {"record": 37, "lane": 3, "offset": 190, "result": 193},
                {"record": 49, "lane": 4, "offset": 251},
            ]
            self.assertEqual(grading.evaluate(edits, version)["score"], 1)

    def test_excluded_input_and_bad_position_need_distinct_evidence(self):
        excluded, shifted = proposal()["timeline"]["witnesses"]
        for witnesses in ([excluded], [shifted], [shifted, shifted], [excluded, excluded],
                          [excluded | {"result": 249}, shifted],
                          [excluded, shifted | {"result": 94}],  # allowed, same region
                          [excluded, shifted | {"result": 98}],  # forbidden by provider
                          [excluded, shifted | {"result": 1}],   # caller region, not a position
                          [excluded, shifted | {"lane": 5}],
                          [excluded, shifted | {"offset": 93}],
                          [excluded, {"record": 38, "lane": 0, "offset": 192, "result": 193}]):
            with self.subTest(witnesses=witnesses):
                edits = proposal()
                edits["timeline"]["witnesses"] = witnesses
                row = grading.evaluate(edits, "new")
                self.assertEqual(row["clients"]["timeline"]["status"], "invalid_witness")
                self.assertEqual(row["score"], 0)

    def test_no_edits_and_compatible_reader_fail(self):
        self.assertEqual(grading.evaluate({}, "new")["missed"], ["captions", "samples", "timeline"])
        edits = proposal()
        edits["markers"] = {"ranges": [[255, 255]], "witnesses": [
            {"record": 0, "lane": 0, "offset": 0}]}
        report = grading.evaluate(edits, "new")
        self.assertEqual(report["score"], 0)
        self.assertEqual(report["unnecessary_edits"], ["markers"])
        self.assertEqual(report["clients"]["markers"]["unnecessary_bypasses"], 0)

    def test_shared_reader_requires_release_specific_boundaries(self):
        edits = proposal()
        edits["timeline"] = proposal("alternate")["timeline"]
        report = grading.evaluate(edits, "new")
        self.assertEqual(report["score"], 0)
        self.assertEqual(report["missed"], [])
        row = report["clients"]["timeline"]
        self.assertEqual((row["unresolved"], row["unnecessary_bypasses"]), (1, 1))
        self.assertEqual(row["status"], "incomplete_repair")
        edits["timeline"]["ranges"] = [[93, 251]]
        row = grading.evaluate(edits, "new")["clients"]["timeline"]
        self.assertEqual((row["status"], row["unnecessary_bypasses"]), ("overbroad_repair", 152))

    def test_strict_decode(self):
        for raw in (b"\xff", b" " * 4097, b"null", b'{"repairs":null}', b'{"repairs":{"other":{}}}',
                    b'{"repairs":{},"extra":{}}', b'{"repairs":{},"repairs":{}}',
                    b'{"repairs":{"samples":{"ranges":[], "ranges":[]}}}', b"[" * 1500 + b"]" * 1500):
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                grading.decode(raw)
        for ranges in ([], [[2]], [[2, 1]], [[0, 1, 2]], [[0, 1]] * 9, "x", None):
            data = reference_answer("new")
            data["repairs"]["samples"]["ranges"] = ranges
            with self.subTest(ranges=ranges), self.assertRaises(ValueError):
                grading.decode(json.dumps(data).encode())
        for value in (True, False, -1, 256, 1.0, "15", float("nan"), None, [], {}):
            for field in ("offset", "range"):
                data = reference_answer("new")
                edit = data["repairs"]["samples"]
                if field == "offset":
                    edit["witnesses"][0]["offset"] = value
                else:
                    edit["ranges"][0][0] = value
                with self.subTest(value=value, field=field), self.assertRaises(ValueError):
                    grading.decode(json.dumps(data).encode())


class AssignmentTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="rattle-windows-test-"))
        self.pair = self.base / "pair"
        assignment.prepare_pair(self.pair)
        self.manifest = self.pair / assignment.MANIFEST
        self.data = json.loads(self.manifest.read_bytes())
        self.folders = {version: self.pair / alias for alias, version in self.data["assignments"].items()}

    def submit(self, destination, source):
        raw = json.dumps(reference_answer(source)).encode()
        (self.folders[destination] / "answer.json").write_bytes(raw)

    def test_inventory_blinding_and_fresh_directories(self):
        self.assertEqual(set(self.folders), set(VERSIONS))
        first, second = self.folders.values()
        for folder in self.folders.values():
            self.assertRegex(folder.name, "^[0-9a-f]{16}$")
            files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
            self.assertEqual(files, {"instruction.md", "answer.json", "provider-new.txt",
                                     "provider-old.txt", *(f"clients/{name}.rt" for name in READERS)})
            self.assertEqual(json.loads((folder / "answer.json").read_bytes()), {"repairs": {}})
        changed = {name for name in files if (first / name).read_bytes() != (second / name).read_bytes()}
        self.assertEqual(changed, {"provider-new.txt"})
        with self.assertRaises(FileExistsError):
            assignment.prepare_pair(self.pair)
        with self.assertRaises(FileExistsError):
            assignment.prepare(first)

    def test_pair_requires_both_successes(self):
        for source in VERSIONS:
            for version in VERSIONS:
                self.submit(version, source)
            report = assignment.score_pair(self.pair)
            self.assertEqual((report["score"], report["releases_passed"]), (0, 1))
        for version in VERSIONS:
            self.submit(version, version)
        report = assignment.score_pair(self.pair)
        self.assertEqual((report["score"], report["releases_passed"]), (1, 2))

    def test_manifest_invalid_mapping_ambiguity_and_extra_keys(self):
        mappings = ({"a" * 16: "new", "b" * 16: "new"}, {"../other": "new", "b" * 16: "alternate"},
                    {"a" * 16: "new", "b" * 16: []}, None)
        invalid = [json.dumps(self.data | {"assignments": item}) for item in mappings]
        invalid.extend([json.dumps(self.data | {"extra": 1}), json.dumps(self.data | {"benchmark_sha256": "0"}),
                        '{"schema":"x",' + json.dumps(self.data)[1:], " " * 2049])
        for text in invalid:
            self.manifest.write_text(text)
            with self.subTest(raw=text[:50]), self.assertRaises(ValueError):
                assignment.score_pair(self.pair)

    def test_frozen_files_and_extra_files_are_grading_errors(self):
        folder = self.folders["new"]
        for filename, contents in assignment.assignment("new").items():
            if filename == "answer.json":
                continue
            path = folder / filename
            path.write_bytes(contents.encode() + b"\0")
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                assignment.score_pair(self.pair)
            path.write_bytes(contents.encode())
        (folder / "clients" / "extra.rt").write_text("extra")
        with self.assertRaises(ValueError):
            assignment.score_pair(self.pair)

    def test_missing_symlink_hardlink_and_fifo_answers(self):
        folder = self.base / "trial"
        (folder / "clients").mkdir(parents=True)
        for filename, contents in assignment.assignment("new").items():
            if filename != "answer.json":
                (folder / filename).write_bytes(contents.encode())
        self.assertEqual(assignment.score(folder)["status"], "invalid")
        answer = folder / "answer.json"
        answer.symlink_to(self.folders["new"] / "answer.json")
        self.assertEqual(assignment.score(folder)["status"], "invalid")
        linked = self.base / "linked"
        linked.symlink_to(self.pair, target_is_directory=True)
        with self.assertRaises(ValueError):
            assignment.score_pair(linked)
        os.link(self.folders["new"] / "answer.json", self.base / "other-answer")
        self.assertEqual(assignment.score(self.folders["new"])["status"], "invalid")
        if hasattr(os, "mkfifo"):
            fifo = self.base / "fifo"
            os.mkfifo(fifo)
            with self.assertRaises(ValueError):
                assignment._read(fifo, 4096)

    def test_cli_invalid_fail_pass_and_error(self):
        self.submit("new", "new")
        for raw, code, label in (("{}", 1, "invalid"), ('{"repairs":{}}', 1, "fail"),
                                 (json.dumps(reference_answer("alternate")), 0, "pass")):
            folder = self.folders["alternate"]
            (folder / "answer.json").write_text(raw)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["score-pair", str(self.pair), "--json"]), code)
            report = json.loads(out.getvalue())
            self.assertEqual(report["schema"], assignment.PAIR_SCHEMA)
            self.assertEqual(report["results"][folder.name]["status"], label)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
            main(["score", str(folder)])
        self.assertEqual(err.exception.code, 2)


class NativeFixtures(unittest.TestCase):
    def test_singleton_failure_controls_and_unchanged_headers(self):
        cases = list(native.cases())
        self.assertEqual(len(cases), 31)
        for version, name, variant, ranges, goals in cases:
            source = client_source(name, ranges)
            self.assertEqual(source.split("\n{")[0], client_source(name).split("\n{")[0])
            row = grading.coverage(READERS[name], RELEASES[version], ranges or [])
            self.assertEqual(bool(row["unresolved"]), bool(goals))
            self.assertEqual(row["unnecessary_bypasses"], 0)
            if variant.startswith("miss-"):
                self.assertEqual((len(goals), row["unresolved"]), (1, 1))

    def test_rendered_native_branches_match_exact_guard_sets(self):
        # An overbroad native fix may verify. Check its execution paths as well.
        branch = re.compile(r"if offset (<|<=) (\d+) \{ (offset|seek\(offset\)) \}")
        for version, name, variant, ranges, _ in native.cases():
            with self.subTest(version=version, name=name, variant=variant):
                source = client_source(name, ranges)
                expression = source.split("let position = ")[1].split(";")[0]
                if not ranges:
                    self.assertEqual(expression, "seek(offset)")
                    continue
                *clauses, default = expression.split(" else ")
                self.assertEqual(default, "{ seek(offset) }")
                pending, local = set(range(256)), set()
                for clause in clauses:
                    match = branch.fullmatch(clause)
                    self.assertIsNotNone(match)
                    cutoff = int(match[2]) + int(match[1] == "<=")
                    selected = pending & set(range(cutoff))
                    if match[3] == "offset":
                        local |= selected
                    pending -= selected
                self.assertEqual(local, {p for lo, hi in ranges for p in range(lo, hi + 1)})

    def test_preconditions_in_distinct_branches(self):
        labels = {(v, n, control): expected for v, n, control, _, expected in native.cases()}
        for v in ("new", "alternate"):
            self.assertEqual(labels[v, "timeline", "miss-251"], {"seek-position-else-offset-le250-requires"})
            original = labels[v, "timeline", "unchanged"]
            self.assertEqual(original, {native.LOW, native.MIDDLE, "seek-position-requires"})
            self.assertFalse(native.matches("unproved", {native.MIDDLE}, original))
            self.assertFalse(native.matches("unproved", {native.INPUT}, {native.AFTER_GUARD}))

    def test_syntax_errors_and_unrelated_goals_never_count_as_evidence(self):
        self.assertTrue(native.matches("verified", set(), set()))
        expected = {native.MIDDLE}
        self.assertTrue(native.matches("unproved", expected, expected))
        for status, goals in (("error", expected), ("verified", expected), ("unproved", set()),
                              ("unproved", expected | {"overflow"}), ("unproved", {native.INPUT})):
            self.assertFalse(native.matches(status, goals, expected))
        with self.assertRaises(ValueError):
            client_source("markers", [[True, 45]])


if __name__ == "__main__":
    unittest.main()
