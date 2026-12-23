"""Build an explainable midfield report from a published Parquet snapshot."""

import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq

from etl import verify_snapshot
from recruitment import build_report


def snapshot_report(directory, team, *, passing_weight=0.5, top=5):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    verify_snapshot(directory, manifest["identity"])
    provenance = manifest["identity"]["provenance"]
    profiles = pq.read_table(directory / "team_season_metrics.parquet")
    midfielders = pq.read_table(directory / "midfielder_season_metrics.parquet")
    seasons = set(profiles["season_id"].to_pylist())
    if len(seasons) != 1 or not set(midfielders["season_id"].to_pylist()) <= seasons:
        raise ValueError("Expected one common season across the snapshot")

    clubs = profiles.drop(["season_id"]).to_pylist()
    targets = [club["club_id"] for club in clubs
               if club["club"].strip().casefold() == team.strip().casefold()]
    if len(targets) != 1:
        choices = ", ".join(sorted(club["club"] for club in clubs))
        raise ValueError(f"Choose exactly one covered club by name from {choices}")

    # Both clubs record one appearance for each match in the season.
    coverage = {"matches": sum(row["matches"] for row in clubs) // 2, "season_id": seasons.pop()}
    report = build_report(clubs, midfielders.drop(["season_id"]).to_pylist(),
                          target_team=targets[0], min_minutes=provenance["minimum_minutes"],
                          passing_weight=passing_weight, top=top, coverage=coverage)
    return {**report, "snapshot_id": manifest["snapshot_id"],
            "source_sha256": provenance["source_sha256"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--team", default="Liverpool")
    parser.add_argument("--passing-weight", type=float, default=0.5)
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path("shortlist.json"))
    args = parser.parse_args()
    try:
        report = snapshot_report(args.snapshot, args.team, passing_weight=args.passing_weight,
                                 top=args.top)
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(report['candidates'])} candidates to {args.output}")


if __name__ == "__main__":
    main()
