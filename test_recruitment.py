import unittest

from recruitment import percentiles, recruitment_report, score_candidates
from test_scout import sample


class RecruitmentTests(unittest.TestCase):
    def test_percentiles_handle_ties_and_sparse_cohorts(self):
        self.assertEqual(percentiles([1, 2, 2, 4]), [0, 50, 50, 100])
        self.assertEqual(percentiles([3, 3]), [50, 50])
        self.assertEqual(percentiles([3]), [50])
        self.assertEqual(percentiles([]), [])

    def test_weights_change_order_and_contributions_reconcile(self):
        rows = [{"player_id": 1, "club_id": 1, "forward_passes_per_90": 10, "interceptions_per_90": 1},
                {"player_id": 2, "club_id": 2, "forward_passes_per_90": 1, "interceptions_per_90": 10}]
        self.assertEqual(score_candidates(rows, 1)[0]["player_id"], 1)
        self.assertEqual(score_candidates(rows, 0)[0]["player_id"], 2)
        scored = score_candidates(rows, 0.5)
        self.assertEqual([r["player_id"] for r in scored], [1, 2])
        self.assertEqual(scored[0]["score"], 50)
        for row in scored:
            self.assertEqual(row["score"], row["passing_points"] + row["interception_points"])
        self.assertEqual(score_candidates(rows[::-1]), scored)

    def test_invalid_weights_and_metrics_are_rejected(self):
        for weight in (-0.1, 1.1, float("nan"), float("inf")):
            with self.subTest(weight=weight), self.assertRaises(ValueError):
                score_candidates([], weight)
        for value in (-1, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                percentiles([value])

    def test_report_filters_and_empty_cohort(self):
        matches, events, players = sample()
        teams = [{"wyId": key, "name": f"Club {key}"} for key in (10, 20, 30, 40)]
        report = recruitment_report(matches, events, players, teams, target_team=10, min_minutes=120)
        self.assertEqual(report["cohort"]["eligible_player_club_rows"], 4)
        self.assertEqual(report["target_team"]["matches"], 1)
        self.assertTrue(all(r["club_id"] != 10 and r["minutes"] >= 120 for r in report["candidates"]))
        empty = recruitment_report(matches, events, players, teams, target_team=10, min_minutes=9999)
        self.assertEqual(empty["candidates"], [])
        self.assertEqual(len(empty["sensitivity"]), 3)
        for args in ({"target_team": 999}, {"target_team": 10, "top": 0}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                recruitment_report(matches, events, players, teams, **args)


if __name__ == "__main__":
    unittest.main()
