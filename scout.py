"""Rank historical midfielders by completed forward passes per 90."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

INPUT_FILES = ("matches_England.json", "events_England.json", "players.json", "teams.json")
MIN_FORWARD_GAIN = 10
DEFAULT_MINUTES = 900


def load_source(directory):
    return tuple(
        json.loads((directory / name).read_text(encoding="utf-8-sig"))
        for name in INPUT_FILES
    )


def tag_ids(event):
    return {tag["id"] for tag in event["tags"]}


def is_forward_pass(event):
    if event["eventName"] != "Pass" or 1801 not in tag_ids(event):
        return False
    positions = event["positions"]
    if len(positions) < 2:
        return False
    start_x, end_x = positions[0]["x"], positions[1]["x"]
    return 0 <= start_x <= end_x <= 100 and end_x - start_x >= MIN_FORWARD_GAIN


def is_interception(event):
    """Identify an event carrying the source interception tag, regardless of type."""
    return 1401 in tag_ids(event)


def dismissals_by_match(events):
    by_match = defaultdict(dict)
    for event in events:
        if event["eventName"] != "Foul" or tag_ids(event).isdisjoint({1701, 1703}):
            continue
        period_start = {"1H": 0, "2H": 45}[event["matchPeriod"]]
        minute = min(90, period_start + event["eventSec"] / 60)
        match = by_match[event["matchId"]]
        key = (event["teamId"], event["playerId"])
        match[key] = min(minute, match.get(key, 90))
    return by_match


def appearance_minutes(match, dismissals):
    minutes = {}
    for team_key, data in match["teamsData"].items():
        team_id = int(team_key)
        formation = data["formation"]
        if not formation["lineup"]:
            raise ValueError(f"Missing lineup for match {match['wyId']}, team {team_id}")
        on_pitch = {row["playerId"]: 0 for row in formation["lineup"]}
        substitutions = formation["substitutions"]
        # Some serialized fixtures encode an absent substitution list as "null".
        if substitutions in (None, "null"):
            substitutions = []
        for sub in sorted(substitutions, key=lambda row: row["minute"]):
            outgoing, incoming = sub["playerOut"], sub["playerIn"]
            minute = max(0, min(90, sub["minute"]))
            start = on_pitch.pop(outgoing)
            key = (team_id, outgoing)
            minutes[key] = max(0, min(minute, dismissals.get(key, 90)) - start)
            on_pitch[incoming] = minute
        for player, start in on_pitch.items():
            key = (team_id, player)
            minutes[key] = max(0, dismissals.get(key, 90) - start)
    return minutes


def validate_sample(matches, events):
    """Reject mismatched or duplicate records before aggregating a sample."""
    if not matches:
        raise ValueError("Provide at least one match")
    match_ids = {match["wyId"] for match in matches}
    if len(match_ids) != len(matches):
        raise ValueError("Duplicate match identifiers")
    if any((match["status"], match["duration"]) != ("Played", "Regular") for match in matches):
        raise ValueError("Expected played, regular-time matches")
    if {event["matchId"] for event in events} != match_ids:
        raise ValueError("Match and event files cover different matches")
    if len({event["id"] for event in events}) != len(events):
        raise ValueError("Duplicate event identifiers")


def rank_players(matches, events, players, *, exclude_team, min_minutes=DEFAULT_MINUTES):
    """Return deterministic player-club rows for a played regular-time sample."""
    if min_minutes < 1:
        raise ValueError("Provide a positive minutes threshold")
    validate_sample(matches, events)
    dismissals = dismissals_by_match(events)
    minutes = Counter()
    covered_matches = defaultdict(set)
    for match in matches:
        match_id = match["wyId"]
        for key, played in appearance_minutes(match, dismissals[match_id]).items():
            minutes[key] += played
            covered_matches[key].add(match_id)

    passes = Counter()
    interceptions = Counter()
    for event in events:
        key = (event["teamId"], event["playerId"])
        if event["matchId"] in covered_matches.get(key, ()):
            passes[key] += is_forward_pass(event)
            interceptions[key] += is_interception(event)

    by_player = {player["wyId"]: player for player in players}
    rows = []
    for (team_id, player_id), played in minutes.items():
        if team_id == exclude_team or played < min_minutes:
            continue
        player = by_player[player_id]
        if player["role"]["name"] != "Midfielder":
            continue
        key = (team_id, player_id)
        rows.append({
            "player_id": player_id,
            "player": player["shortName"],
            "club_id": team_id,
            "minutes": round(played, 2),
            "matches": len(covered_matches[key]),
            "forward_passes": passes[key],
            "forward_passes_per_90": 90 * passes[key] / played,
            "interceptions": interceptions[key],
            "interceptions_per_90": 90 * interceptions[key] / played,
        })
    return sorted(rows, key=lambda row: (
        -row["forward_passes_per_90"], row["player_id"], row["club_id"]
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--output", type=Path, default=Path("midfielders.csv"))
    parser.add_argument("--min-minutes", type=int, default=DEFAULT_MINUTES)
    args = parser.parse_args()

    matches, events, players, teams = load_source(args.data_dir)
    team_names = {team["wyId"]: team["name"] for team in teams}
    liverpool_id = next(team_id for team_id, name in team_names.items() if name == "Liverpool")
    if len(matches) != 380 or len({match["seasonId"] for match in matches}) != 1:
        raise ValueError("Expected all 380 matches from one English league season")
    if {match["dateutc"][:4] for match in matches} != {"2017", "2018"}:
        raise ValueError("Expected the 2017/18 league season")

    rows = rank_players(matches, events, players, exclude_team=liverpool_id,
                        min_minutes=args.min_minutes)
    columns = ["player_id", "player", "club_id", "club", "minutes", "matches",
               "forward_passes", "forward_passes_per_90", "interceptions", "interceptions_per_90"]
    with args.output.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "club": team_names[row["club_id"]],
                             "forward_passes_per_90": round(row["forward_passes_per_90"], 4),
                             "interceptions_per_90": round(row["interceptions_per_90"], 4)})
    print(f"Wrote {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
