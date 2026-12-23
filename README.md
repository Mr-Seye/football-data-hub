# Football Data Hub

How does the midfield shortlist for Liverpool change when a scout prioritises forward passes over interceptions? This project traces a historical recruitment question from Wyscout event IDs through team and player metrics to a ranked shortlist.

## Try the scouting dashboard

From the repository root, run the following command with Python 3.10 or newer. The demo uses the checked-in [Liverpool report](recruitment_example.json) and the standard library. It runs offline without AWS credentials or the original dataset.

```sh
python dashboard.py
```

Open `shortlist.html` in a browser. Select a midfielder to inspect their minutes, counts, percentile ranks and weighted points. Switch from **Balanced** to **Interceptions only** or **Passing only** to see why the leader changes from Matić to Ndidi or Fàbregas. Each view draws on rankings computed across the entire eligible cohort. Re-ranking just the five visible players would miss Ndidi.

To explore another club, generate a JSON report using the [recruitment command](#midfield-recruitment-brief) below, then run `python dashboard.py shortlist.json`. The generated HTML includes the report's chosen weights and the three standard scenarios. It embeds the player data in the file, so anyone with a copy can see it. Open the generated file directly. The repository's `dashboard.html` is the template.

## From events to a shortlist

| Stage | What to inspect |
| --- | --- |
| [Source audit](#repeat-the-real-data-audit) | Trace a per-90 rate back to match events and appearances. |
| [Team profiles](#team-profiles) | Compare Liverpool's activity with the other 19 clubs. |
| [Recruitment brief](#midfield-recruitment-brief) | See how the cutoff, exclusions and weights affect the result. |
| [Parquet publication](#publish-curated-parquet-tables) | Inspect the two reusable tables and the snapshot manifest. |

## Original passing benchmark

A recruitment analyst wants to explore which players from other Premier League clubs might have suited a Liverpool midfield brief in 2017–18. The full brief prioritizes ball progression and ball-winning. This milestone measures one part of that brief by ranking broadly classified midfielders by completed forward passes per 90.

The unit is a player–club season. The input is one frozen Wyscout release, with players joined by ID and clubs taken from match appearances. The default cutoff is 900 estimated minutes at a single club. A qualifying event is a Wyscout Pass with accurate tag 1801 and an endpoint at least 10 percentage points closer to the opponent's goal along the pitch length. This is a project-defined measure. The minutes estimate uses starting lineups, substitutions, and timed dismissal events, with the clock capped at 90 minutes. The source publishes a broad main role for each player. Treat midfielders as a proxy cohort for this iteration and label the results accordingly.

**Acceptance criteria.** Inspect one Liverpool match and two non-Liverpool matches. Verify a starter's and a substitute's minutes from raw lineups and substitutions. Check outcome tags and starting and ending coordinates for qualifying and nonqualifying passes. Generate a deterministic full-season table containing club, player, minutes, appearances, pass count and passes per 90. Reconcile one player's rate from event IDs and appearance minutes.

**Verification status.** The four fixture tests pass. On 24 November 2026, the real-data audit covered 380 matches and 643,150 events, generating 116 eligible player–club rows. The audit records three real match samples and reconciles the top row from event IDs and appearance minutes. See `audit_report.json` for source checksums and the evidence. Minutes use a nominal 90-minute clock while event counts include stoppage time. Interception counts and rates now use event tag 1401 across all event types. The recruitment brief below combines both metrics and includes the target club's profile. [Wyscout event and tag reference](https://support.wyscout.com/matches-wyid-events)

## Reproduce the audit

1. Download the events and matches archives plus the player and team metadata from the Wyscout release. The associated paper identifies the release as CC BY 4.0. Retain the source attribution and confirm the license on the individual Figshare items for any data you redistribute. [Source paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC6817871/) · [Figshare dataset](https://doi.org/10.6084/m9.figshare.c.4415000.v2)
2. Extract `events_England.json`, `matches_England.json`, `players.json` and `teams.json` into a local `data` directory beside the notebook. The notebook prints SHA-256 checksums when using real input.
3. Start Jupyter in this project directory, open `source_audit.ipynb`, set `USE_FIXTURE = False` in the first code cell, and run all cells. The fixture setting lets you try the workflow without downloading data.
4. From the same directory, run the tests and then generate the full-season table. The script uses Python 3.10+ and the standard library.

   ```powershell
   python -m unittest -v
   python scout.py data --output midfielders.csv
   ```

## Repeat the real-data audit

Run the following commands with Python 3.10+ from the repository root.

    python audit_source.py data --download
    python scout.py data --output midfielders.csv
    python -m unittest -v

The downloader uses fixed Figshare file IDs and reuses existing JSON files. By default the audit writes `data/audit_report.json`, keeping the reviewed `audit_report.json` at the repository root intact. The full-season ETL checks the bytes of each extracted file against the reviewed SHA-256 values before parsing it. A missing or changed file stops publication, even if the JSON still looks valid. This includes changes to whitespace or encoding. To recover, rerun the download command with a fresh directory and point the ETL there. For a deliberate source revision, review the new checksums, coverage, sample events and metric changes before replacing the committed report in a separate change. Source archives and metadata belong to Pappalardo and Massucco, Soccer match event dataset (2019), https://doi.org/10.6084/m9.figshare.c.4415000.v2.

The recorded samples have substitutions at 57, 61 and 68 minutes, yielding nominal starter/substitute pairs of 57/33, 61/29 and 68/22 minutes. The top row is Chelsea midfielder Fàbregas, with 646 qualifying passes and approximately 2,309.57 minutes, giving 25.1736 per 90. This ranks the single forward-pass metric. The two-metric shortlist below uses a separate ranking.

## Automated checks

GitHub Actions runs `python -m unittest discover -v` on pushes and pull requests using Python 3.10 and 3.12. Run the same command locally from the repository root. CI installs requirements.txt before running the fixture tests. The tests need no dataset download. Open the pull request’s Checks tab to inspect the result for each Python version.

## Interceptions

The CSV includes `interceptions` and `interceptions_per_90`, counting each event with tag 1401 once. All event types qualify, including events carrying other tags. The original forward-pass ordering is retained. This observable defensive action is one component of the recruitment brief. Opponent possession and team context affect opportunities to intercept.

The 2017–18 audit finds 35,336 interception-tagged events across Pass (14,016), Others on the ball (19,815), Duel (1,430), and Shot (75). The report includes raw examples and the forward-pass leader's 86 interception event IDs, reconciling to 3.3513 per 90. Counts include stoppage time and use the existing nominal-minute denominator. Run the audit and CLI commands above to reproduce both metrics. [Wyscout tag definitions](https://support.wyscout.com/matches-wyid-events)

## Local setup

Use Python 3.10 or newer. Create a virtual environment from the repository root and install the project dependencies.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -v
.venv\Scripts\python -m jupyterlab
```

On macOS or Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`. Open `source_audit.ipynb` in JupyterLab. The default notebook uses synthetic fixtures. Follow the real-data audit commands above and set `USE_FIXTURE = False` to inspect the downloaded season.

The analytical command-line scripts use the Python standard library. The Parquet ETL also uses pandas and PyArrow. `requirements.txt` includes these dependencies alongside JupyterLab and its Python kernel with compatible major-version bounds. It is a dependency specification rather than a complete environment lock.

## Team profiles

```powershell
python team_profiles.py data --output team_profiles.csv
```

Each CSV row covers one club's full 2017–18 league season. It includes match coverage, completed forward-pass and interception totals, and rates per match. Team totals include all events assigned to that club in its matches, across player roles. Every club has 38 matches, including Liverpool. The audit report stores the 20 profiles and checks their totals against the underlying event counts.

Liverpool records 5,827 qualifying forward passes and 1,590 interception-tagged events, equivalent to 153.3421 and 41.8421 per match. These describe event activity in the covered season. Opponent possession, game state and player roles affect these rates. The recruitment report presents these figures alongside the analyst's chosen weights.

## Midfield recruitment brief

```powershell
python recruitment.py data --team Liverpool --passing-weight 0.5 --top 5 --output shortlist.json
```

The brief prioritizes forward passing and interceptions by broadly classified midfielders. It uses the same 900-minute player–club cutoff and excludes the target club. `--min-minutes` changes the cutoff. The JSON records coverage dates, source checksums, the eligible cohort, raw metrics, score contributions and the target team's observed profile. `recruitment_example.json` is the full-season default example.

Equal weights are an analyst-selected starting assumption. Set `--passing-weight` between zero and one. The interception weight is the remainder. Team profile percentiles describe the target among the 20 clubs. Player percentiles compare each candidate with the other eligible player–club rows. The target team's rates provide context for deciding the brief, while the analyst specifies the scoring priorities.

For each player metric, percentile = 100 × (number of lower-valued peers + half the number of equal-valued peers) / number of peers. Tied metrics share a rank, and a singleton cohort receives 50. The score is passing weight × passing percentile + interception weight × interception percentile. Contributions sum to the score. Equal scores are ordered by player ID then club ID. Changing the minutes cutoff changes the comparison cohort. A player represented at multiple clubs can have multiple eligible rows.

The report compares passing weights of 0, 0.5 and 1 on the same eligible cohort. In the default historical example, the leaders are Ndidi for interceptions alone, Matić for equal weights, and Fàbregas for passing alone. All five default candidates' interception counts and per-90 rates were reconciled to source events and appearance minutes.

The 380-match season ends on 13 May 2018, and these are retrospective comparisons. Broad source roles, nominal minutes and unadjusted event rates limit the model. Evaluating tactical fit requires role-specific evidence and consideration of possession, opposition and off-ball behaviour. Historical eligibility does not establish transfer availability or affordability. The current score measures performance against the selected two-metric brief.

### Reuse a published snapshot

Once you have a snapshot from the ETL below, use its directory as the input. You can explore another club or change the scoring weights without loading the raw events again.

```powershell
python snapshot_report.py curated/<snapshot-id> --team Liverpool --passing-weight 0.5 --top 5 --output shortlist.json
```

Replace `<snapshot-id>` with the ID printed by the ETL. The reader checks both files against the manifest before scoring. Choose an exact covered club name, ignoring case and surrounding spaces. An unmatched or ambiguous name produces an error with the covered clubs. The target club is excluded before computing player percentiles. The minutes cutoff comes from the snapshot because players below it have already been filtered out. Publish a new snapshot to change the cutoff.

Both paths use the same scoring and sensitivity calculations. The snapshot report includes its ID, source checksums, season ID and match count. Each match contributes two team appearances. The marts omit match dates, which remain available in the raw-event report.

## Publish curated Parquet tables

```powershell
python -m pip install -r requirements.txt
python etl.py data --output-dir curated
```

The ETL prints a snapshot directory under `curated/<snapshot-id>/`. It contains `team_season_metrics.parquet`, `midfielder_season_metrics.parquet` and `manifest.json`. Both tables include `season_id` and `club_id`. The team table has one row per club-season, keyed by season and club. The midfielder table has one row per eligible player-club-season, keyed by season, club and player. It includes every club, including Liverpool, and uses the source main role and a default 900-minute cutoff. `--min-minutes` changes this cutoff.

The full-season run produced 20 team rows and 121 midfielder rows. Excluding Liverpool from the midfielder table yields the 116-row recruitment cohort. Metric definitions and nominal minutes match the existing analytical scripts. Names are retained from the source metadata. Explicit Arrow schemas preserve integer IDs and counts, floating-point rates, and string labels. Parquet files use Snappy compression and omit the pandas index.

The manifest records table schemas, row counts, Parquet checksums, logical content checksums, source-file checksums, transformation-code checksums, the minutes threshold and Python/pandas/PyArrow versions. These values determine the snapshot identifier. Identical inputs, code, configuration and environment reuse the existing verified snapshot. Code or environment changes can produce a new identifier.

Publication writes and verifies both tables and the manifest in a temporary directory on the same filesystem, then renames the complete directory into place. Failed writes preserve earlier snapshots. Concurrent identical runs converge on the same checked snapshot. Readers should consume a returned snapshot path and ignore `.staging-*` directories left by an interrupted process. A rerun reports a corrupted published snapshot and preserves it for investigation. Use a new output directory to rebuild cleanly.

This local publication step prepares the tables and provenance for the S3/Athena pipeline in issue #3. The next infrastructure step will place each table under its own S3 location and register its schema in the Glue Data Catalog.

## AWS analytics foundation

The `infra` Terraform configuration provisions S3 storage, explicit Glue tables and an Athena workgroup for one curated snapshot. It uploads both Parquet marts and their manifest, with checksum checks before registration. Start with [the AWS deployment guide](infra/README.md) for account configuration, mock tests, deployment, verification queries and teardown. The default region is `eu-west-2`, and the workgroup has a configurable 100 MiB per-query scan cutoff.
