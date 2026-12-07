"""Create a small, real Parquet snapshot for mocked Terraform tests."""

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from etl import build_marts, publish_snapshot
from test_scout import sample

matches, events, players = sample()
matches = [{**match, "seasonId": 181150} for match in matches]
teams = [{"wyId": key, "name": f"Club {key}"} for key in (10, 20, 30, 40)]
tables = build_marts(matches, events, players, teams, min_minutes=120)
with tempfile.TemporaryDirectory() as temporary:
    snapshot = publish_snapshot(tables, Path(temporary), {"source": "terraform fixture"})
    shutil.copytree(snapshot, Path(__file__).parent / "fixture", dirs_exist_ok=True)
    corrupted = Path(__file__).parent / "fixture-corrupt"
    shutil.copytree(snapshot, corrupted, dirs_exist_ok=True)
    with (corrupted / "team_season_metrics.parquet").open("ab") as output:
        output.write(b"corrupted")
