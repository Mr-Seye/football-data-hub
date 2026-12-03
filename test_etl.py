import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pyarrow.parquet as pq

from etl import SCHEMAS, build_marts, publish_snapshot
from test_scout import sample


class EtlTests(unittest.TestCase):
    def setUp(self):
        matches, events, players = sample()
        matches = [{**match, "seasonId": 181150} for match in matches]
        teams = [{"wyId": key, "name": f"Club {key}"} for key in (10, 20, 30, 40)]
        self.tables = build_marts(matches, events, players, teams, min_minutes=120)
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def test_round_trip_schemas_counts_and_repeat_runs(self):
        output = publish_snapshot(self.tables, self.root, {"source": "fixture"})
        manifest = json.loads((output / "manifest.json").read_text())
        for name, table in self.tables.items():
            actual = pq.read_table(output / f"{name}.parquet")
            self.assertTrue(actual.equals(table))
            self.assertTrue(actual.schema.equals(SCHEMAS[name]))
            self.assertEqual(manifest["tables"][name]["rows"], table.num_rows)
        before = (output / "manifest.json").stat().st_mtime_ns
        self.assertEqual(publish_snapshot(self.tables, self.root, {"source": "fixture"}), output)
        self.assertEqual((output / "manifest.json").stat().st_mtime_ns, before)
        changed = publish_snapshot(self.tables, self.root, {"source": "new fixture"})
        self.assertNotEqual(changed, output)

    def test_corruption_is_reported_and_preserved(self):
        output = publish_snapshot(self.tables, self.root, {})
        path = output / "team_season_metrics.parquet"
        path.write_bytes(b"corrupted")
        with self.assertRaisesRegex(ValueError, "checksum"):
            publish_snapshot(self.tables, self.root, {})
        self.assertEqual(path.read_bytes(), b"corrupted")

    def test_failed_write_preserves_previous_snapshot(self):
        existing = publish_snapshot(self.tables, self.root, {})
        original = pq.write_table
        calls = 0

        def fail_second(table, path, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("Simulated write failure")
            return original(table, path, **kwargs)

        with patch("etl.pq.write_table", side_effect=fail_second), self.assertRaises(OSError):
            publish_snapshot(self.tables, self.root, {"source": "new fixture"})
        self.assertEqual(list(self.root.iterdir()), [existing])

    def test_concurrent_publication_converges(self):
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: publish_snapshot(self.tables, self.root, {}), range(2)))
        self.assertEqual(results[0], results[1])
        self.assertEqual(list(self.root.iterdir()), [results[0]])


if __name__ == "__main__":
    unittest.main()
