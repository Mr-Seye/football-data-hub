import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

from dashboard import render


class PanelParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.panels = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "button":
            self.targets.append(attributes)
        if "id" in attributes:
            self.panels[attributes["id"]] = "hidden" not in attributes


class DashboardTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).with_name("recruitment_example.json")
        self.report = json.loads(source.read_text(encoding="utf-8"))

    def test_demo_preserves_rankings_and_decodes_source_names(self):
        page = render(self.report)
        self.assertEqual(page.count('class="scenario"'), 3)
        for label in ("N. Matić", "W. Ndidi", "Fàbregas", "116", "94.78"):
            self.assertIn(label, page)
        self.assertLess(page.index("N. Matić"), page.index("Mikel Merino"))
        self.assertNotIn("<script src=", page)

    def test_controls_point_to_distinct_panels_with_one_selection_per_group(self):
        parser = PanelParser()
        parser.feed(render(self.report))
        targets = [button["aria-controls"] for button in parser.targets]
        self.assertEqual(len(targets), 18)  # Three briefs and five players in each.
        self.assertCountEqual(targets, parser.panels.keys())
        selected = []
        for button in parser.targets:
            pressed = button["aria-pressed"] == "true"
            self.assertEqual(pressed, parser.panels[button["aria-controls"]])
            if pressed:
                selected.append(button["data-group"])
        self.assertCountEqual(selected, ["brief", "brief-0", "brief-1", "brief-2"])

    def test_custom_brief_is_first_and_retains_its_candidates(self):
        self.report["weights"] = {"passing": 0.7, "interceptions": 0.3}
        self.report["candidates"][0]["player"] = "Custom leader"
        page = render(self.report)
        self.assertEqual(page.count('class="scenario"'), 4)
        self.assertIn("70% passing", page)
        self.assertLess(page.index("Custom leader"), page.index("W. Ndidi"))

    def test_empty_shortlist_and_snapshot_without_match_dates(self):
        self.report.update(coverage={"season_id": 181150, "matches": 380},
                           snapshot_id="abc123", candidates=[], sensitivity=[],
                           status="No midfielders satisfy the minutes and club filters")
        self.report["cohort"]["eligible_player_club_rows"] = 0
        page = render(self.report)
        self.assertIn("No midfielders", page)
        self.assertIn("abc123", page)
        self.assertNotIn("N. Matić", page)

    def test_escapes_user_data_after_decoding_unicode(self):
        self.report["target_team"]["club"] = "A & B"
        self.report["candidates"][0]["player"] = r"\u003cscript>alert(1)</script>"
        page = render(self.report)
        self.assertIn("A &amp; B", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("<script>alert", page)
