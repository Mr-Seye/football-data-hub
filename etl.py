"""Publish versioned Parquet marts from the frozen Wyscout English season."""

import argparse
import hashlib
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from scout import DEFAULT_MINUTES, INPUT_FILES, rank_players
from team_profiles import team_profiles

SCHEMAS = {
    "team_season_metrics": pa.schema([
        ("season_id", pa.int64()), ("club_id", pa.int64()), ("club", pa.string()),
        ("matches", pa.int64()), ("forward_passes", pa.int64()),
        ("forward_passes_per_match", pa.float64()), ("interceptions", pa.int64()),
        ("interceptions_per_match", pa.float64()),
    ]),
    "midfielder_season_metrics": pa.schema([
        ("season_id", pa.int64()), ("player_id", pa.int64()), ("player", pa.string()),
        ("club_id", pa.int64()), ("club", pa.string()), ("minutes", pa.float64()),
        ("matches", pa.int64()), ("forward_passes", pa.int64()),
        ("forward_passes_per_90", pa.float64()), ("interceptions", pa.int64()),
        ("interceptions_per_90", pa.float64()),
    ]),
}


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def json_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")


def build_marts(matches, events, players, teams, min_minutes=DEFAULT_MINUTES):
    seasons = {match["seasonId"] for match in matches}
    if len(seasons) != 1:
        raise ValueError("Expected one season")
    season_id = next(iter(seasons))
    names = {team["wyId"]: team["name"] for team in teams}
    rows = {
        "team_season_metrics": team_profiles(matches, events),
        "midfielder_season_metrics": rank_players(matches, events, players,
                                                   exclude_team=None, min_minutes=min_minutes),
    }
    tables = {}
    for name, records in rows.items():
        schema = SCHEMAS[name]
        enriched = [{**row, "season_id": season_id, "club": names[row["club_id"]]} for row in records]
        frame = pd.DataFrame(enriched, columns=schema.names)
        keys = ["season_id", "club_id"]
        if "player_id" in schema.names:
            keys.append("player_id")
        if frame.isnull().any().any() or frame.duplicated(keys).any():
            raise ValueError(f"Null values or duplicate keys in {name}")
        tables[name] = pa.Table.from_pandas(frame, schema=schema, preserve_index=False).replace_schema_metadata(None)
    return tables


def verify_snapshot(directory, identity):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["identity"] != identity or set(manifest["tables"]) != set(SCHEMAS):
        raise ValueError("Snapshot manifest differs from expected identity")
    if manifest["snapshot_id"] != digest(json_bytes(identity)):
        raise ValueError("Snapshot identifier differs from expected identity")
    for name, metadata in manifest["tables"].items():
        path = directory / f"{name}.parquet"
        if digest(path.read_bytes()) != metadata["sha256"]:
            raise ValueError(f"Snapshot checksum mismatch for {name}")
        table = pq.read_table(path)
        if table.num_rows != metadata["rows"] or not table.schema.equals(SCHEMAS[name]):
            raise ValueError(f"Snapshot schema or row count mismatch for {name}")
        schema = [{"name": field.name, "type": str(field.type)} for field in table.schema]
        if metadata["schema"] != schema:
            raise ValueError(f"Snapshot manifest schema mismatch for {name}")
        if digest(json_bytes(table.to_pydict())) != identity["table_content_sha256"][name]:
            raise ValueError(f"Snapshot content mismatch for {name}")
    return directory


def publish_snapshot(tables, output_root, provenance):
    if set(tables) != set(SCHEMAS):
        raise ValueError("Expected both team and midfielder marts")
    identity = {"provenance": provenance,
                "table_content_sha256": {name: digest(json_bytes(table.to_pydict()))
                                         for name, table in tables.items()}}
    snapshot_id = digest(json_bytes(identity))
    output_root.mkdir(parents=True, exist_ok=True)
    target = output_root / snapshot_id
    if target.exists():
        return verify_snapshot(target, identity)
    with TemporaryDirectory(prefix=".staging-", dir=output_root) as staging:
        payload = Path(staging) / "snapshot"
        payload.mkdir()
        manifest = {"snapshot_id": snapshot_id, "identity": identity, "tables": {}}
        for name, table in tables.items():
            path = payload / f"{name}.parquet"
            pq.write_table(table, path, compression="snappy")
            manifest["tables"][name] = {
                "rows": table.num_rows, "sha256": digest(path.read_bytes()),
                "schema": [{"name": field.name, "type": str(field.type)} for field in table.schema],
            }
        (payload / "manifest.json").write_bytes(json_bytes(manifest) + b"\n")
        verify_snapshot(payload, identity)
        try:
            payload.rename(target)
        except OSError:
            if not target.exists():
                raise
            verify_snapshot(target, identity)
    return target


def load_audited_inputs(data_dir, audit_path=Path(__file__).with_name("audit_report.json")):
    """Compare the bytes we parse with the reviewed Wyscout release."""
    reference = json.loads(audit_path.read_text(encoding="utf-8"))["sources"]
    records = []
    sources = {}
    for name in INPUT_FILES:
        expected = reference.get(name, {}).get("sha256")
        if not expected:
            raise ValueError(f"Missing reference checksum for {name} in {audit_path}")
        payload = (data_dir / name).read_bytes()
        sources[name] = digest(payload)
        if sources[name] != expected:
            raise ValueError(f"Source checksum mismatch for {name}. "
                             f"Expected {expected}, got {sources[name]}. "
                             "Download the audited release into a clean data directory.")
        records.append(json.loads(payload.decode("utf-8-sig")))
    return records, sources


def run_etl(data_dir, output_root, min_minutes=DEFAULT_MINUTES):
    records, sources = load_audited_inputs(data_dir)
    matches, events, players, teams = records
    if len(matches) != 380 or {match["seasonId"] for match in matches} != {181150}:
        raise ValueError("Expected the full 2017–18 English league season")
    tables = build_marts(matches, events, players, teams, min_minutes)
    team_rows = tables["team_season_metrics"].to_pydict()
    if len(team_rows["club_id"]) != 20 or set(team_rows["matches"]) != {38}:
        raise ValueError("Expected 20 clubs with 38 matches each")
    code_root = Path(__file__).parent
    provenance = {"source_sha256": sources, "minimum_minutes": min_minutes,
                  "source_collection": "https://doi.org/10.6084/m9.figshare.c.4415000.v2",
                  "code_sha256": {name: digest((code_root / name).read_bytes())
                                  for name in ("etl.py", "scout.py", "team_profiles.py")},
                  "versions": {"python": platform.python_version(), "pandas": pd.__version__,
                               "pyarrow": pa.__version__}}
    return publish_snapshot(tables, output_root, provenance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("curated"))
    parser.add_argument("--min-minutes", type=int, default=DEFAULT_MINUTES)
    args = parser.parse_args()
    print(run_etl(args.data_dir, args.output_dir, args.min_minutes))


if __name__ == "__main__":
    main()
