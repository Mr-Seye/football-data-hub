"""Export team event totals and per-match rates for the audited season."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from scout import is_forward_pass, is_interception, load_source, validate_sample


def team_profiles(matches, events):
    validate_sample(matches, events)
    appearances = Counter()
    teams_by_match = {}
    for match in matches:
        team_ids = {int(key) for key in match["teamsData"]}
        if len(team_ids) != 2:
            raise ValueError("Expected two teams per match")
        teams_by_match[match["wyId"]] = team_ids
        appearances.update(team_ids)

    passes = Counter()
    interceptions = Counter()
    for event in events:
        team_id = event["teamId"]
        if team_id not in teams_by_match[event["matchId"]]:
            raise ValueError("Event team is absent from match")
        passes[team_id] += is_forward_pass(event)
        interceptions[team_id] += is_interception(event)

    return [{
        "club_id": club_id,
        "matches": appearances[club_id],
        "forward_passes": passes[club_id],
        "forward_passes_per_match": passes[club_id] / appearances[club_id],
        "interceptions": interceptions[club_id],
        "interceptions_per_match": interceptions[club_id] / appearances[club_id],
    } for club_id in sorted(appearances)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--output", type=Path, default=Path("team_profiles.csv"))
    args = parser.parse_args()
    matches, events, _, teams = load_source(args.data_dir)
    rows = team_profiles(matches, events)
    if len(matches) != 380 or {m["seasonId"] for m in matches} != {181150}:
        raise ValueError("Expected the full 2017–18 English league season")
    if len(rows) != 20 or any(row["matches"] != 38 for row in rows):
        raise ValueError("Expected 20 clubs with 38 matches each")
    names = {team["wyId"]: team["name"] for team in teams}
    columns = ["club_id", "club", "matches", "forward_passes", "forward_passes_per_match",
               "interceptions", "interceptions_per_match"]
    with args.output.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "club": names[row["club_id"]],
                             "forward_passes_per_match": round(row["forward_passes_per_match"], 4),
                             "interceptions_per_match": round(row["interceptions_per_match"], 4)})
    print(f"Wrote {len(rows)} team profiles to {args.output}")


if __name__ == "__main__":
    main()
