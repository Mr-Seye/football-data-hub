"""Render a recruitment report as a standalone HTML file."""

import argparse
import json
import re
from html import escape
from pathlib import Path
from string import Template


def label(value):
    # Some Wyscout names contain literal Unicode escapes after JSON decoding.
    decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), value)
    return escape(decoded)


def button(group, key, contents, selected):
    pressed = "true" if selected else "false"
    return (f'<button type="button" data-group="{group}" aria-controls="{key}" '
            f'aria-pressed="{pressed}">{contents}</button>')


def player_detail(row, key, selected):
    metrics = []
    for title, prefix, field in (("Forward passes", "passing", "forward_passes"),
                                 ("Interceptions", "interception", "interceptions")):
        metrics.append(f"""
            <div class="metric {prefix}">
              <div><b>{title}</b><strong>{row[prefix + '_points']:.2f} pts</strong></div>
              <div class="track"><span style="width:{row[prefix + '_percentile']:.3f}%"></span></div>
              <div>{row[field]:,} total <span>{row[prefix + '_percentile']:.1f} percentile</span></div>
            </div>""")
    return f"""
        <article id="{key}" {'' if selected else 'hidden'}>
          <div class="eyebrow">Player profile</div>
          <h2>{label(row['player'])}</h2>
          {label(row['club'])} &middot; {row['minutes']:,.0f} minutes
          <div class="score"><strong>{row['score']:.2f}</strong> / 100</div>
          {''.join(metrics)}
          <p>Bars show percentile ranks among eligible midfielders. Weighted points add up to the score before rounding.</p>
        </article>"""


def scenario(index, rows, weight, status):
    key = f"brief-{index}"
    players, details = [], []
    for rank, row in enumerate(rows, start=1):
        player_key = f"{key}-{rank}"
        cells = f"""
            <span>{rank:02}</span>
            <span><b>{label(row['player'])}</b><small>{label(row['club'])}</small></span>
            <span>{row['forward_passes_per_90']:.2f}</span>
            <span>{row['interceptions_per_90']:.2f}</span>
            <b>{row['score']:.2f}</b>"""
        players.append(button(key, player_key, cells, rank == 1))
        details.append(player_detail(row, player_key, rank == 1))

    return f"""
      <section class="scenario" id="{key}" {'' if index == 0 else 'hidden'}>
        <div class="ranking">
          <div class="weights">{weight:.1%} forward passing &middot; {1-weight:.1%} interceptions</div>
          <div class="columns"><span>#</span><span>Player / Club</span>
            <span>Fwd / 90</span><span>Int / 90</span><span>Score</span></div>
          {''.join(players) or '<p>' + label(status) + '</p>'}
        </div>
        <div aria-live="polite">{''.join(details)}</div>
      </section>"""


def render(report):
    team, cohort = report["target_team"], report["cohort"]
    # Use the complete precomputed scenarios. Re-scoring only the top rows
    # would change the comparison cohort and miss players outside the top five.
    briefs = {report["weights"]["passing"]: report["candidates"]}
    for item in report["sensitivity"]:
        briefs.setdefault(item["passing_weight"], item["candidates"])

    names = {0: "Interceptions only", 0.5: "Balanced", 1: "Passing only"}
    controls, panels = [], []
    for index, (weight, rows) in enumerate(briefs.items()):
        title = names.get(weight, f"{weight * 100:g}% passing")
        controls.append(button("brief", f"brief-{index}", title, index == 0))
        panels.append(scenario(index, rows, weight, report["status"]))

    source = label(report.get("snapshot_id", "Raw event report"))
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    return Template(template).substitute(
        club=label(team["club"]), matches=f"{team['matches']:,}",
        passing=f"{team['forward_passes_per_match']:.2f}",
        interceptions=f"{team['interceptions_per_match']:.2f}",
        count=f"{cohort['eligible_player_club_rows']:,}",
        minutes=f"{cohort['minimum_minutes_at_club']:,}",
        controls="".join(controls), panels="".join(panels), source=source,
        interpretation=label(report["interpretation"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, nargs="?", default=Path("recruitment_example.json"))
    parser.add_argument("--output", type=Path, default=Path("shortlist.html"))
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    args.output.write_text(render(report), encoding="utf-8")
    print(f"Open {args.output} in your browser")


if __name__ == "__main__":
    main()
