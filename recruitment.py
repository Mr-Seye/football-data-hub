"""Create an explainable historical midfield shortlist from audited events."""

import argparse
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from pathlib import Path

from scout import DEFAULT_MINUTES, INPUT_FILES, load_source, rank_players
from team_profiles import team_profiles


def percentiles(values):
    """Rank against the other cohort members, sharing tied ranks equally."""
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("Metrics must be finite and nonnegative")
    ordered = sorted(values)
    if len(values) == 1:
        return [50.0]
    return [100 * (bisect_left(ordered, value)
                   + (bisect_right(ordered, value) - bisect_left(ordered, value) - 1) / 2)
            / (len(values) - 1) for value in values]


def score_candidates(rows, passing_weight=0.5):
    if not math.isfinite(passing_weight) or not 0 <= passing_weight <= 1:
        raise ValueError("Passing weight must be between zero and one")
    passing = percentiles([row["forward_passes_per_90"] for row in rows])
    interceptions = percentiles([row["interceptions_per_90"] for row in rows])
    scored = []
    for row, pass_rank, interception_rank in zip(rows, passing, interceptions):
        pass_points = passing_weight * pass_rank
        interception_points = (1 - passing_weight) * interception_rank
        scored.append({**row, "passing_percentile": pass_rank,
                       "interception_percentile": interception_rank,
                       "passing_points": pass_points, "interception_points": interception_points,
                       "score": pass_points + interception_points})
    return sorted(scored, key=lambda row: (-row["score"], row["player_id"], row["club_id"]))


def recruitment_report(matches, events, players, teams, *, target_team, min_minutes=DEFAULT_MINUTES,
                       passing_weight=0.5, top=5):
    names = {team["wyId"]: team["name"] for team in teams}
    profiles = [{**row, "club": names[row["club_id"]]} for row in team_profiles(matches, events)]
    players_at_clubs = rank_players(matches, events, players, exclude_team=target_team,
                                    min_minutes=min_minutes)
    candidates = [{**row, "club": names[row["club_id"]]} for row in players_at_clubs]
    coverage = {"matches": len(matches), "first_match": min(m["dateutc"] for m in matches),
                "last_match": max(m["dateutc"] for m in matches)}
    return build_report(profiles, candidates, target_team=target_team, min_minutes=min_minutes,
                        passing_weight=passing_weight, top=top, coverage=coverage)


def build_report(profiles, midfielders, *, target_team, min_minutes, passing_weight, top, coverage):
    """Score a cohort already filtered to the source minutes threshold."""
    if top < 1:
        raise ValueError("Shortlist size must be positive")
    by_club = {row["club_id"]: row for row in profiles}
    if target_team not in by_club:
        raise ValueError("Target team is absent from the covered matches")
    candidates = [row for row in midfielders if row["club_id"] != target_team]
    scored = score_candidates(candidates, passing_weight)
    team_passing = percentiles([row["forward_passes_per_match"] for row in profiles])
    team_interceptions = percentiles([row["interceptions_per_match"] for row in profiles])
    target_index = next(i for i, row in enumerate(profiles) if row["club_id"] == target_team)
    return {
        "brief": "Historical midfielder who contributes forward passing and interceptions",
        "weights": {"passing": passing_weight, "interceptions": 1 - passing_weight},
        "weight_basis": "Analyst-selected priorities. Default equal weights are a starting assumption.",
        "cohort": {"role": "Midfielder (source main role)", "minimum_minutes_at_club": min_minutes,
                   "eligible_player_club_rows": len(candidates), "excluded_club_id": target_team},
        "coverage": coverage,
        "target_team": {**by_club[target_team],
                        "passing_percentile": team_passing[target_index],
                        "interception_percentile": team_interceptions[target_index]},
        "candidates": scored[:top],
        "status": "ok" if scored else "No midfielders satisfy the minutes and club filters",
        "sensitivity": [{"passing_weight": weight, "candidates": score_candidates(candidates, weight)[:top]}
                        for weight in (0.0, 0.5, 1.0)],
        "interpretation": "Scores reflect this historical cohort and the selected brief. Team rates provide context. "
                          "The model uses broad roles, nominal minutes, and unadjusted event rates. "
                          "Possession, opposition, off-ball behaviour, cost and transfer availability need further evidence.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--team", default="Liverpool")
    parser.add_argument("--min-minutes", type=int, default=DEFAULT_MINUTES)
    parser.add_argument("--passing-weight", type=float, default=0.5)
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path("shortlist.json"))
    args = parser.parse_args()
    matches, events, players, teams = load_source(args.data_dir)
    if len(matches) != 380 or {m["seasonId"] for m in matches} != {181150}:
        raise ValueError("Expected the full 2017–18 English league season")
    targets = [team["wyId"] for team in teams if team["name"].casefold() == args.team.casefold()]
    if len(targets) != 1:
        raise ValueError("Choose one team by its source name")
    report = recruitment_report(matches, events, players, teams, target_team=targets[0],
                                min_minutes=args.min_minutes, passing_weight=args.passing_weight, top=args.top)
    report["source_sha256"] = {name: hashlib.sha256((args.data_dir / name).read_bytes()).hexdigest()
                               for name in INPUT_FILES}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(report['candidates'])} candidates to {args.output}")


if __name__ == "__main__":
    main()
