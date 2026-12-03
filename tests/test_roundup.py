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
            it("jobs", "Postdoc", "2027-01-10", "2026-12-05"), it("jobs", "Old job", "", "2026-11-28"),
            it("funding", "NSF grant", "2027-01-20", "2026-12-02"), it("awards", "Teaching award", "2026-12-20", None),
            it("funding", "Far deadline", "2027-06-01", None), it("conferences", "GSA", "2027-03-01", "2026-12-09"),
            it("library", "Dataset", "2026-12-01", "2026-12-01"), it("lists", "[Question] Clickers", "2026-12-04", "2026-12-04"),
            it("sites", "New lab", "", "2026-12-15"), it("people", "Ana", "", "2026-12-11"), it("people", "Old member", "", None),
        ] + [it("articles", f"Paper {n}", "2026-12-01", "2026-12-01") for n in range(13)]

    def test_sections(self):
        iss = roundup.issue(self.items, "2026-12", D(2027, 1, 1))
        sec = {s["id"]: s for s in iss["sections"]}
        self.assertEqual([i["t"] for i in sec["jobs"]["items"]], ["Postdoc"])                  # November's job is out
        self.assertEqual([i["t"] for i in sec["funding"]["items"]], ["NSF grant"])
        self.assertEqual([i["t"] for i in sec["deadlines"]["items"]], ["NSF grant"])                    # due in the 45 days after Jan 1
        self.assertEqual([i["t"] for i in sec["events"]["items"]], ["GSA"])
        self.assertEqual([i["t"] for i in sec["lists"]["items"]], ["[Question] Clickers"])
        self.assertEqual((len(sec["articles"]["items"]), sec["articles"]["more"]), (10, 3))
        self.assertEqual([i["t"] for i in sec["community"]["items"]], ["New lab"])
        self.assertEqual(sec["community"]["people"]["count"], 1)
        self.assertEqual(iss["label"], "December 2026")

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
