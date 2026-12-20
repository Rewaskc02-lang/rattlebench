"""Consistency checks for prepared trials and legacy answer-only imports."""

from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from tracks.contracts.manifest import validate_manifest, write_manifest


class TrialManifestTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.manifest = self.root / ".trial.json"
        self.cases = {
            name: {
                "instruction.md": "Read the release.\n",
                "provider.txt": f"{name} → u8\n",
                "client.rt": "client()\n",
                "answer.json": "{}\n",
            }
            for name in ("one", "two")
        }
        for name, files in self.cases.items():
            folder = self.root / name
            folder.mkdir()
            for file, text in files.items():
                (folder / file).write_bytes(text.encode())
        write_manifest(self.root, self.cases, "revision")

    def validate(self):
        return validate_manifest(self.root, self.cases, "revision")

    def test_grader_only_manifest_and_mutable_answers(self):
        document = json.loads(self.manifest.read_text())
        self.assertEqual(document["benchmark_sha256"], "revision")
        self.assertEqual(len(document["files"]), 6)
        for name, files in self.cases.items():
            self.assertNotIn(f"{name}/answer.json", document["files"])
            self.assertEqual(set(files), {p.name for p in (self.root / name).iterdir()})
            (self.root / name / "answer.json").write_text('{"decision":"reuse"}')
        self.assertTrue(self.validate())
        with self.assertRaises(FileExistsError):
            write_manifest(self.root, self.cases, "replacement")

    def test_legacy_and_harbor_imports_are_unbound(self):
        self.manifest.rename(self.root / "original")
        self.assertFalse(self.validate())
        answers = self.root / "import"
        (answers / "one").mkdir(parents=True)
        (answers / "one/answer.json").write_text("{}")
        self.assertFalse(validate_manifest(answers, self.cases, "revision"))

    def test_grader_revision_or_assignment_changes(self):
        with self.assertRaises(ValueError):
            validate_manifest(self.root, self.cases, "different")
        self.cases["one"]["provider.txt"] = "changed"
        with self.assertRaises(ValueError):
            self.validate()

    def test_changing_both_file_and_manifest_still_fails(self):
        key = "two/provider.txt"
        (self.root / key).write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, key):
            self.validate()
        document = json.loads(self.manifest.read_text())
        document["files"][key] = sha256(b"other").hexdigest()
        self.manifest.write_text(json.dumps(document))
        with self.assertRaises(ValueError):
            self.validate()

    def test_missing_files_and_links_are_rejected(self):
        for index, key in enumerate(("one/client.rt", "one/answer.json", "two", ".trial.json")):
            with self.subTest(key=key):
                path = self.root / key
                saved = self.root / f"original-{index}"
                path.rename(saved)
                if key != ".trial.json":
                    with self.assertRaises(ValueError):
                        self.validate()
                path.symlink_to(saved)
                with self.assertRaises(ValueError):
                    self.validate()
                path.rename(self.root / f"link-{index}")
                saved.rename(path)

    def test_dangling_manifest_is_not_an_unbound_import(self):
        self.manifest.rename(self.root / "original")
        self.manifest.symlink_to("absent")
        with self.assertRaises(ValueError):
            self.validate()

    def test_malformed_manifest_is_rejected(self):
        for text in ("{", "null", '{"files":{},"files":{}}'):
            self.manifest.write_text(text)
            with self.assertRaises(ValueError):
                self.validate()
