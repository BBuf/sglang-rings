import hashlib
import json
from pathlib import Path
import runpy
import unittest

check = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/check_publication.py"))


class PublicationTests(unittest.TestCase):
    def setUp(self):
        folder = check["SITE"] + "assets/data/"
        head = "a" * 40
        hashes = {}
        self.responses = {}
        for name in ("rings.js", "lookup.js"):
            digest = hashlib.sha256(name.encode()).hexdigest()
            hashes[name] = digest
            self.responses[f"{folder}{name}?v={head}-{digest[:12]}"] = name.encode()
        self.responses[folder + "snapshot.json"] = json.dumps({
            "head": head, "date": "2026-12-12", "sha256": hashes
        }).encode()
        self.responses[check["UPSTREAM"]] = json.dumps({"sha": head}).encode()

    def test_same_day_different_revision(self):
        self.assertTrue(check["inspect"](self.responses.__getitem__)["same_revision"])
        self.responses[check["UPSTREAM"]] = json.dumps({"sha": "b" * 40}).encode()
        report = check["inspect"](self.responses.__getitem__)
        self.assertFalse(report["same_revision"])
        self.assertTrue(report["compare"].endswith("a"*40 + "..." + "b"*40))

    def test_mixed_bundles(self):
        for name in ("rings.js", "lookup.js"):
            responses = self.responses.copy()
            responses[next(u for u in responses if name in u)] = b"older"
            with self.assertRaisesRegex(ValueError, name):
                check["inspect"](responses.__getitem__)
