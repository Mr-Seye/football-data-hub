import unittest

from team_profiles import team_profiles
from test_scout import sample


class TeamProfileTests(unittest.TestCase):
    def test_counts_rates_and_zero_events(self):
        matches, events, _ = sample()
        events[1]["tags"] += [{"id": 1401}, {"id": 1401}]
        events[4]["tags"].append({"id": 1401})
        rows = {row["club_id"]: row for row in team_profiles(matches, events)}
        self.assertEqual(rows[20]["matches"], 2)
        self.assertEqual(rows[20]["forward_passes"], 3)
        self.assertEqual(rows[20]["forward_passes_per_match"], 1.5)
        self.assertEqual(rows[20]["interceptions"], 2)
        self.assertEqual(rows[20]["interceptions_per_match"], 1)
        self.assertEqual(rows[40]["interceptions_per_match"], 0)
        self.assertEqual(sum(row["matches"] for row in rows.values()), 2 * len(matches))

    def test_rejects_invalid_coverage_and_team(self):
        matches, events, _ = sample()
        for invalid in (events[:-2], events + [events[0]], [{**events[0], "teamId": 999}, *events[1:]]):
            with self.subTest(events=len(invalid)), self.assertRaises(ValueError):
                team_profiles(matches, invalid)

    def test_order_is_stable_for_reordered_inputs(self):
        matches, events, _ = sample()
        self.assertEqual(team_profiles(matches, events), team_profiles(matches[::-1], events[::-1]))


if __name__ == "__main__":
    unittest.main()
