"""Download the frozen Wyscout release and audit the English league sample."""

import argparse
import hashlib
import io
import json
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

from scout import appearance_minutes, dismissals_by_match, is_forward_pass, is_interception, load_source, rank_players
from team_profiles import team_profiles

SOURCES = {
    "matches_England.json": (14464622, "matches_England.json"),
    "events_England.json": (14464685, "events_England.json"),
    "players.json": (15073721, None),
    "teams.json": (15073697, None),
}


def download(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, (file_id, member) in SOURCES.items():
        target = directory / name
        if target.exists():
            continue
        url = f"https://ndownloader.figshare.com/files/{file_id}"
        with urllib.request.urlopen(url, timeout=120) as response:
            payload = response.read()
        if member:
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                entries = [path for path in archive.namelist() if Path(path).name == member]
                if len(entries) != 1:
                    raise ValueError(f"Expected exactly one archive member for {member}")
                payload = archive.read(entries[0])
        json.loads(payload)
        temporary = target.with_suffix(".tmp")
        temporary.write_bytes(payload)
        temporary.replace(target)


def audit(directory):
    matches, events, players, teams = load_source(directory)
    if len(matches) != 380 or {m["seasonId"] for m in matches} != {181150}:
        raise ValueError("Expected the 380-match 2017–18 English league release")
    team_names = {t["wyId"]: t["name"] for t in teams}
    liverpool = next(key for key, name in team_names.items() if name == "Liverpool")
    rows = rank_players(matches, events, players, exclude_team=liverpool)
    if not rows:
        raise ValueError("No eligible midfielders")
    dismissals = dismissals_by_match(events)
    selected = [next(m for m in matches if str(liverpool) in m["teamsData"])]
    selected.extend([m for m in matches if str(liverpool) not in m["teamsData"]][:2])
    samples = []
    for match in selected:
        minutes = appearance_minutes(match, dismissals[match["wyId"]])
        team, formation = next((int(key), data["formation"]) for key, data in match["teamsData"].items()
                               if data["formation"]["substitutions"] not in (None, "null", []))
        sub = formation["substitutions"][0]
        match_events = [e for e in events if e["matchId"] == match["wyId"]]
        passes = [e for e in match_events if e["eventName"] == "Pass"]
        samples.append({
            "match_id": match["wyId"], "label": match["label"], "team_id": team,
            "first_substitution": sub,
            "outgoing_minutes": minutes[(team, sub["playerOut"])],
            "incoming_minutes": minutes[(team, sub["playerIn"])],
            "qualifying_pass": next(e for e in passes if is_forward_pass(e)),
            "nonqualifying_pass": next(e for e in passes if not is_forward_pass(e)),
        })
    leader = rows[0]
    appearances = []
    for match in matches:
        minutes = appearance_minutes(match, dismissals[match["wyId"]])
        key = (leader["club_id"], leader["player_id"])
        if key in minutes:
            appearances.append({"match_id": match["wyId"], "minutes": minutes[key]})
    covered = {row["match_id"] for row in appearances}
    pass_ids = [e["id"] for e in events if e["matchId"] in covered
                and (e["teamId"], e["playerId"]) == (leader["club_id"], leader["player_id"])
                and is_forward_pass(e)]
    total_minutes = sum(row["minutes"] for row in appearances)
    interception_events = [e for e in events if is_interception(e)]
    profiles = team_profiles(matches, events)
    if len(profiles) != 20 or any(row["matches"] != 38 for row in profiles):
        raise ValueError("Expected 20 team profiles with 38 matches each")
    if sum(row["interceptions"] for row in profiles) != len(interception_events):
        raise ValueError("Team interception reconciliation failed")
    if sum(row["forward_passes"] for row in profiles) != sum(is_forward_pass(e) for e in events):
        raise ValueError("Team passing reconciliation failed")
    interception_ids = [e["id"] for e in interception_events if e["matchId"] in covered
                        and (e["teamId"], e["playerId"]) == (leader["club_id"], leader["player_id"])]
    if len(interception_ids) != leader["interceptions"] or abs(90 * len(interception_ids) / total_minutes - leader["interceptions_per_90"]) > 1e-10:
        raise ValueError("Interception reconciliation failed")
    if len(pass_ids) != leader["forward_passes"] or abs(90 * len(pass_ids) / total_minutes - leader["forward_passes_per_90"]) > 1e-10:
        raise ValueError("Leader reconciliation failed")
    return {
        "source_collection": "https://doi.org/10.6084/m9.figshare.c.4415000.v2",
        "sources": {name: {"url": f"https://ndownloader.figshare.com/files/{file_id}",
                             "sha256": hashlib.sha256((directory / name).read_bytes()).hexdigest()}
                    for name, (file_id, _) in SOURCES.items()},
        "matches": len(matches), "events": len(events), "eligible_player_club_rows": len(rows),
        "role_counts": dict(Counter(p["role"]["name"] for p in players)),
        "sample_matches": samples,
        "leader": {**leader, "club": team_names[leader["club_id"]]},
        "leader_appearances": appearances, "leader_forward_pass_event_ids": pass_ids,
        "leader_interception_event_ids": interception_ids,
        "interception_tag": 1401,
        "interception_event_types": dict(Counter(e["eventName"] for e in interception_events)),
        "interception_examples": interception_events[:3],
        "team_profiles": [{**row, "club": team_names[row["club_id"]]} for row in profiles],
        "minutes_method": "Nominal 90 minutes, lineup/substitutions and timed dismissals. Stoppage-time events are included; minutes exclude added time.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--output", type=Path, help="Defaults to audit_report.json inside data_dir")
    args = parser.parse_args()
    output = args.output or args.data_dir / "audit_report.json"
    if args.download:
        download(args.data_dir)
    result = audit(args.data_dir)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Audited {result['matches']} matches and {result['events']} events in {output}")


if __name__ == "__main__":
    main()
