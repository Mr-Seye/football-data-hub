import unittest

from scout import appearance_minutes, is_forward_pass, rank_players


def sample():
    def team(starters, substitutions=None):
        return {"formation": {
            "lineup": [{"playerId": player} for player in starters],
            "substitutions": substitutions or [],
        }}

    def match(match_id, teams):
        return {"wyId": match_id, "status": "Played", "duration": "Regular",
                "dateutc": f"2018-01-0{match_id} 15:00:00", "teamsData": teams}

    matches = [
        match(1, {"10": team([1]), "20": team([2, 3], [
            {"playerOut": 2, "playerIn": 4, "minute": 60}
        ])}),
        match(2, {"20": team([2, 3, 4]), "30": team([5])}),
        match(3, {"30": team([5]), "40": team([6])}),
    ]

    def event(event_id, match_id, club, player, end_x=50, tag=1801):
        return {"id": event_id, "matchId": match_id, "teamId": club,
                "playerId": player, "eventName": "Pass", "matchPeriod": "2H",
                "eventSec": 300, "tags": [{"id": tag}],
                "positions": [{"x": 40, "y": 50}, {"x": end_x, "y": 55}]}

    events = [
        event(1, 1, 10, 1), event(2, 1, 20, 2),
        event(3, 1, 20, 3, end_x=49), event(4, 1, 20, 4, tag=1802),
        event(5, 2, 20, 2), event(6, 2, 20, 4), event(7, 2, 30, 5),
        event(8, 3, 30, 5), event(9, 3, 40, 6),
    ]
    players = [
        {"wyId": player, "shortName": f"Demo player {player}",
         "role": {"name": "Defender" if player == 6 else "Midfielder"}}
        for player in range(1, 7)
    ]
    return matches, events, players


class ScoutingTests(unittest.TestCase):
    def test_forward_pass_boundary_and_accuracy(self):
        _, events, _ = sample()
        self.assertTrue(is_forward_pass(events[1]))
        self.assertFalse(is_forward_pass(events[2]))
        self.assertFalse(is_forward_pass(events[3]))
        self.assertFalse(is_forward_pass({**events[1], "positions": []}))

    def test_substitution_and_dismissal_minutes(self):
        matches, _, _ = sample()
        minutes = appearance_minutes(matches[0], {(20, 3): 75})
        self.assertEqual(minutes, {(10, 1): 90, (20, 2): 60, (20, 3): 75, (20, 4): 30})

    def test_ranking_filters_and_audit_counts(self):
        matches, events, players = sample()
        rows = rank_players(matches, events, players, exclude_team=10, min_minutes=120)
        self.assertEqual([row["player_id"] for row in rows], [2, 5, 4, 3])
        top = rows[0]
        self.assertEqual((top["minutes"], top["matches"], top["forward_passes"]), (150, 2, 2))
        self.assertEqual(top["forward_passes_per_90"], 1.2)
        self.assertEqual(rows[-1]["forward_passes"], 0)

    def test_refuses_incomplete_and_duplicate_event_coverage(self):
        matches, events, players = sample()
        for records in (events[:-2], events + [events[0]]):
            with self.subTest(records=len(records)), self.assertRaises(ValueError):
                rank_players(matches, records, players, exclude_team=10)


if __name__ == "__main__":
    unittest.main()
