"""Check kit completeness, blank answers and the no-overwrite rule."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from integrations import participant as kit
from tracks.upgrade_windows.assignment import assignment as windows


class ParticipantTests(unittest.TestCase):
    def test_only_starters(self):
        files = kit.payloads("development")
        manifest = json.loads(files["manifest.json"])
        self.assertEqual(manifest["revision"], "development")
        self.assertEqual(manifest["schema"], "rattlebench-participant-kit/2")
        self.assertEqual(manifest["benchmark_sha256"], kit.benchmark_digest())
        self.assertEqual(len(manifest["review"]), 16)
        self.assertEqual(len(kit.catalog()), 25)
        expected = {"LICENSE", "NOTICE", "README.md", "manifest.json"}
        for task in kit.catalog():
            base = f"implementation/{task}/"
            self.assertEqual(files[base+"solution.rt"], kit.starter(task).encode())
            self.assertEqual(files[base+"instruction.md"], kit.prompt(task).encode())
            expected.update((base+"instruction.md", base+"solution.rt"))
        for task in kit.CASES:
            base = f"review/{task}/"
            self.assertEqual(json.loads(files[base+"answer.json"]), {})
            expected.update(base+k for k in ("instruction.md","provider.txt","client.rt","answer.json"))
        for task in kit.TASKS:
            for k,v in kit.files_for(task).items():
                key = f"repair/{task}/{k}"
                expected.add(key)
                self.assertEqual(files[key],v.encode())
        for base, source in [("windows/byte-windows/", windows("new")),
                             ("multicaller/frame-reservation/", kit.upgrade_assignment())]:
            self.assertEqual(json.loads(files[base+"answer.json"]), {"repairs":{}})
            for name,text in source.items():
                expected.add(base + name)
                self.assertEqual(files[base+name], text.encode())
        self.assertEqual(set(files), expected)
        self.assertEqual(manifest["original_files_sha256"], {
            key:sha256(files[key]).hexdigest() for key in expected - {"manifest.json","README.md"}})
        self.assertFalse(any(p.endswith((".py", ".sh", ".whl", ".exe")) for p in files))

    def test_reproducible_and_exclusive(self):
        root = Path(tempfile.mkdtemp())
        dest = root / "one.zip"
        with patch.object(kit, "revision", return_value="development"):
            kit.write(dest)
            kit.write(root / "two.zip")
            with self.assertRaises(FileExistsError):
                kit.write(dest)
        self.assertEqual(dest.read_bytes(), (root / "two.zip").read_bytes())
        with ZipFile(dest) as archive:
            self.assertIsNone(archive.testzip())
            self.assertTrue(all(p.startswith("participant-kit/") for p in archive.namelist()))

    def test_source_without_git(self):
        with patch.object(kit.subprocess, "check_output", side_effect=FileNotFoundError):
            self.assertEqual(kit.revision(), "unversioned")
