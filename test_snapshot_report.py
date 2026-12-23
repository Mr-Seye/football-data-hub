import tempfile
import unittest
from pathlib import Path

from etl import build_marts, publish_snapshot
from recruitment import recruitment_report
from snapshot_report import snapshot_report
from test_scout import sample


class SnapshotReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        matches, events, players = sample()
        matches = [dict(match, seasonId=181150) for match in matches]
        teams = [{"wyId": key, "name": f"Club {key}"} for key in (10, 20, 30, 40)]
        self.source = matches, events, players, teams

    def publish(self, minutes=120):
        tables = build_marts(*self.source, min_minutes=minutes)
        return publish_snapshot(tables, self.root, {"minimum_minutes": minutes,
                                                     "source_sha256": {"matches": "example"}})

    def test_same_ranking_and_context_as_raw_events(self):
        directory = self.publish()
        for club, weight in [(10, 0.5), (20, 0.75), (30, 0)]:
            with self.subTest(club=club, weight=weight):
                raw = recruitment_report(*self.source, target_team=club, min_minutes=120,
                                         passing_weight=weight, top=2)
                actual = snapshot_report(directory, f"  club {club} ", passing_weight=weight, top=2)
                for key in raw.keys() - {"coverage"}:
                    self.assertEqual(actual[key], raw[key], key)
                self.assertEqual(actual["coverage"], {"matches": 3, "season_id": 181150})
                self.assertEqual(actual["snapshot_id"], directory.name)
                self.assertEqual(actual["source_sha256"], {"matches": "example"})

    def test_unknown_and_ambiguous_names_are_rejected(self):
        self.source[3][0]["name"] = "CLUB 20"
        directory = self.publish()
        for name in ("Club 20", "Club 999", ""):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "exactly one"):
                snapshot_report(directory, name)

    def test_no_eligible_rows_preserves_published_cutoff(self):
        report = snapshot_report(self.publish(minutes=999), "Club 10")
        self.assertEqual(report["cohort"]["minimum_minutes_at_club"], 999)
        self.assertEqual(report["candidates"], [])
        self.assertIn("No midfielders", report["status"])

    def test_corrupt_snapshot_is_rejected_before_scoring(self):
        directory = self.publish()
        with (directory / "midfielder_season_metrics.parquet").open("ab") as handle:
            handle.write(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            snapshot_report(directory, "Club 10")
