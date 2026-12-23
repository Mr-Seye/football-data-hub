import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from etl import digest, load_audited_inputs, run_etl
from scout import INPUT_FILES


class SourceContractTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.audit = self.root / "audit.json"
        self.sources = {}
        for index, name in enumerate(INPUT_FILES):
            payload = json.dumps([index]).encode("utf-8-sig")
            (self.root / name).write_bytes(payload)
            self.sources[name] = {"sha256": digest(payload)}
        self.audit.write_text(json.dumps({"sources": self.sources}))

    def test_hashes_cover_exact_bytes_used_for_decoding(self):
        records, hashes = load_audited_inputs(self.root, self.audit)
        self.assertEqual(records, [[0], [1], [2], [3]])
        self.assertEqual(hashes, {n: s["sha256"] for n, s in self.sources.items()})

    def test_valid_json_with_changed_contents_fails_for_each_source(self):
        for name in INPUT_FILES:
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(b"[]")
                with self.assertRaisesRegex(ValueError, name):
                    load_audited_inputs(self.root, self.audit)
                path.write_bytes(original)

    def test_incomplete_reference_fails_closed(self):
        del self.sources["teams.json"]
        self.audit.write_text(json.dumps({"sources": self.sources}))
        with self.assertRaisesRegex(ValueError, "teams.json"):
            load_audited_inputs(self.root, self.audit)

    def test_etl_stops_before_aggregation_and_preserves_prior_output(self):
        output = self.root / "curated"
        output.mkdir()
        existing = output / "prior"
        existing.write_bytes(b"untouched")
        with patch("etl.build_marts") as build:
            with self.assertRaisesRegex(ValueError, "matches_England.json"):
                run_etl(self.root, output)
            build.assert_not_called()
        self.assertEqual(list(output.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b"untouched")
