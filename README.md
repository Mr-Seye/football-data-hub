# Football Data Hub

## First milestone

A recruitment analyst wants to explore which players from other Premier League clubs might have suited a Liverpool midfield brief in 2017–18. The full brief prioritizes ball progression and ball-winning. This milestone measures one part of that brief by ranking broadly classified midfielders by completed forward passes per 90.

The unit is a player–club season. The input is one frozen Wyscout release, with players joined by ID and clubs taken from match appearances. The default cutoff is 900 estimated minutes at a single club. A qualifying event is a Wyscout Pass with accurate tag 1801 and an endpoint at least 10 percentage points closer to the opponent's goal along the pitch length. This is a project-defined measure. The minutes estimate uses starting lineups, substitutions, and timed dismissal events, with the clock capped at 90 minutes. The source publishes a broad main role for each player. Treat midfielders as a proxy cohort for this iteration and label the results accordingly.

**Acceptance criteria.** Inspect one Liverpool match and two non-Liverpool matches. Verify a starter's and a substitute's minutes from raw lineups and substitutions. Check outcome tags and starting and ending coordinates for qualifying and nonqualifying passes. Generate a deterministic full-season table containing club, player, minutes, appearances, pass count and passes per 90. Reconcile one player's rate from event IDs and appearance minutes.

**Verification status.** The code and notebook checks run against synthetic fixtures. This environment could not resolve the Figshare download host. The 380-match run and manual checks on real records are pending. The next iteration can use event tag 1401 as an interception proxy once the source audit shows how often and where it occurs. The shortlist will also need a team profile and a documented way to combine progression and ball-winning. [Wyscout event and tag reference](https://support.wyscout.com/matches-wyid-events)

## Reproduce the audit

1. Download the events and matches archives plus the player and team metadata from the Wyscout release. The associated paper identifies the release as CC BY 4.0. Retain the source attribution and confirm the license on the individual Figshare items for any data you redistribute. [Source paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC6817871/) · [Figshare dataset](https://doi.org/10.6084/m9.figshare.c.4415000.v2)
2. Extract `events_England.json`, `matches_England.json`, `players.json` and `teams.json` into a local `data` directory beside the notebook. The notebook prints SHA-256 checksums when using real input.
3. Start Jupyter in this project directory, open `source_audit.ipynb`, set `USE_FIXTURE = False` in the first code cell, and run all cells. The fixture setting lets you try the workflow without downloading data.
4. From the same directory, run the tests and then generate the full-season table. The script uses Python 3.10+ and the standard library.

   ```powershell
   python -m unittest -v
   python scout.py data --output midfielders.csv
   ```
