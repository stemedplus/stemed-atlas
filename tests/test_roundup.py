import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from stemed_atlas import build, roundup

D = dt.date


def it(s, t, w="", f=None, **kw):
    x = {"s": s, "t": t, "u": "https://x/" + t, "w": w, "x": "", "d": kw.pop("d", []), "a": False, "p": []}
    if f is not None:
        x["f"] = f
    x.update(kw)
    return x


class FirstSeen(unittest.TestCase):
    def test_first_run_uses_own_dates_only(self):
        items = [it("library", "Dep", "2026-11-03"), it("jobs", "Job", "2027-01-15"), it("people", "Ana", since="2026-11-20"),
                 it("articles", "Future", "2027-02-01")]
        roundup.first_seen(items, [], D(2026, 12, 3))
        self.assertEqual([i["f"] for i in items], ["2026-11-03", None, "2026-11-20", None])   # a job's date is a deadline

    def test_later_runs_keep_dates_and_mark_new_today(self):
        old = [dict(it("jobs", "Job"), f=None), dict(it("library", "Dep"), f="2026-11-03")]
        items = [it("jobs", "Job"), it("library", "Dep"), it("jobs", "New job")]
        roundup.first_seen(items, old, D(2026, 12, 10))
        self.assertEqual([i["f"] for i in items], [None, "2026-11-03", "2026-12-10"])


class Issue(unittest.TestCase):
    def setUp(self):
        self.items = [
            # Coming up for the December issue sent Jan 1 means January and February.
            it("funding", "NSF grant", "2027-01-20", None), it("awards", "Teaching award", "2027-02-27", None),
            it("funding", "December deadline", "2026-12-15", "2026-12-02"),            # already passed: not shown
            it("funding", "March deadline", "2027-03-03", "2026-12-02"),               # after the window
            it("funding", "Rolling fund", "", "2026-12-08"),                            # new, no deadline
            it("jobs", "Postdoc", "2027-01-10", None, due="2027-01-10"),
            it("jobs", "Open until filled", "2026-12-05", "2026-12-05"),               # w is the posting date
            it("jobs", "Old posting", "2026-11-02", "2026-11-02"),
            it("conferences", "GSA Section", "2027-02-10", None, end="2027-02-12"),
            it("pd", "Summer institute", "2027-06-01", None),
            it("conferences", "AGU", "2026-12-08", None, x="New Orleans, USA", end="2026-12-12"),   # took place
            it("library", "Dataset", "2026-12-01", "2026-12-01"), it("lists", "[Question] Clickers", "2026-12-04", "2026-12-04"),
            it("sites", "New lab", "", "2026-12-15"), it("people", "Ana", "", "2026-12-11"), it("people", "Old member", "", None),
        ] + [it("articles", f"Paper {n}", "2026-12-01", "2026-12-01") for n in range(13)]

    def test_coming_up_and_looking_back(self):
        iss = roundup.issue(self.items, "2026-12", D(2027, 1, 1))
        sec = {s["id"]: s for s in iss["sections"]}
        names = lambda k: [i["t"] for i in sec[k]["items"]]
        self.assertEqual(iss["ahead"], {"from": "2027-01-01", "to": "2027-02-28", "label": "January and February"})
        self.assertEqual(names("deadlines"), ["NSF grant", "Teaching award", "Rolling fund"])
        self.assertEqual(names("jobs"), ["Postdoc", "Open until filled"])
        self.assertEqual(names("events"), ["GSA Section"])
        self.assertEqual(names("happened"), ["AGU"])
        self.assertEqual(sec["happened"]["items"][0]["end"], "2026-12-12")
        self.assertEqual(names("lists"), ["[Question] Clickers"])
        self.assertEqual((len(sec["articles"]["items"]), sec["articles"]["more"]), (10, 3))
        self.assertEqual(names("community"), ["New lab"])
        self.assertEqual(sec["community"]["people"]["count"], 1)
        self.assertEqual([s["part"] for s in iss["sections"]][:3], ["ahead"] * 3)

    def test_preview_looks_ahead_from_today(self):
        iss = roundup.issue(self.items, "2026-12", D(2026, 12, 3))
        self.assertEqual(iss["ahead"]["label"], "December and January")
        self.assertIn("December deadline", [i["t"] for i in iss["sections"][0]["items"]])

    def test_archive_keeps_issues_and_skips_months_before_tracking(self):
        archive, preview = roundup.update({}, self.items, D(2026, 12, 3), tracking_since="2026-12-03")
        self.assertEqual(archive, {})                                        # November ended before tracking began
        self.assertTrue(preview["preview"]) ; self.assertEqual(preview["month"], "2026-12")
        archive, _ = roundup.update(archive, self.items, D(2027, 1, 1), tracking_since="2026-12-03")
        self.assertEqual(list(archive), ["2026-12"])
        frozen = json.dumps(archive)
        archive, _ = roundup.update(archive, self.items[:1], D(2027, 1, 2), tracking_since="2026-12-03")
        self.assertEqual(json.dumps(archive), frozen)                       # an issue isn't rewritten
        self.assertIn("STEMEd+ Roundup: December 2026", roundup.rss(archive, "https://x/"))


class Build(unittest.TestCase):
    def test_build_writes_roundup_files(self):
        out = Path(tempfile.mkdtemp())
        build.build(out, Path(__file__).with_name("fixtures"), D(2026, 12, 1))
        data = json.loads((out / "roundups.json").read_text())
        self.assertEqual(data["preview"]["month"], "2026-12")
        atlas = json.loads((out / "atlas.json").read_text())
        self.assertEqual(atlas["tracking_since"], "2026-12-01")
        self.assertTrue(all("f" in i for i in atlas["items"]))
        self.assertTrue((out / "roundup.xml").read_text().startswith("<?xml"))


if __name__ == "__main__":
    unittest.main()
