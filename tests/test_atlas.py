import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from stemed_atlas import build, tagging

FIX = Path(__file__).with_name("fixtures")
TODAY = dt.date(2026, 12, 1)


class TaggingTests(unittest.TestCase):
    def test_shared_disciplines_match_words(self):
        self.assertEqual(tagging.discipline_labels_for("Geoscience education; Science identity"), ["Earth Science"])
        self.assertIn("Chemistry", tagging.discipline_labels_for("Chemistry Education Research"))
        self.assertEqual(tagging.discipline_labels_for("Literary theory"), [])

    def test_topics_come_from_categories_first(self):
        self.assertEqual(tagging.topic_ids_for("", {"funding.kinds": ["Outreach and informal learning"]}), ["informal_education"])
        self.assertIn("assessment_evaluation_research", tagging.topic_ids_for("", {"grad_programs": ["all"]}))

    def test_topics_from_words(self):
        tags = tagging.topic_ids_for("Science identity; qualitative coding")
        self.assertIn("identity_motivation_belonging", tags)
        self.assertIn("assessment_evaluation_research", tags)

    def test_loose_words_do_not_count(self):
        self.assertEqual(tagging.topic_ids_for("Early Career Award; School of Education; research faculty"), [])

    def test_both_rule_files_are_valid(self):
        self.assertEqual(len(tagging.disciplines()), 17)
        self.assertEqual([t["label"] for t in tagging.topics()], [
            "Formal education", "Informal education", "Student learning", "Identity, motivation, and belonging",
            "Equity and broadening participation", "Assessment, evaluation, and education research"])


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.items, self.status = build.gather(FIX, TODAY)
        self.by = {}
        for it in self.items:
            self.by.setdefault(it["s"], []).append(it)

    def test_every_source_is_read(self):
        self.assertTrue(all(s["ok"] for s in self.status), self.status)
        self.assertEqual(sorted(self.by), ["articles", "awards", "conferences", "funding", "grad", "jobs", "library", "pd", "people"])

    def test_people_without_interests_are_left_out(self):
        self.assertEqual([p["t"] for p in self.by["people"]], ["Ana Geo", "Ben Lit"])
        ana = self.by["people"][0]
        self.assertEqual(ana["d"], ["Earth Science"])
        self.assertIn("identity_motivation_belonging", ana["p"])

    def test_library_and_recent_articles(self):
        self.assertEqual([i["t"] for i in self.by["library"]], ["Yucca moth plates"])
        self.assertEqual([i["t"] for i in self.by["articles"]], ["Self-efficacy in physics labs"])   # the 2025 one is too old
        self.assertIn("identity_motivation_belonging", self.by["articles"][0]["p"])

    def test_board_tags_are_kept(self):
        self.assertEqual(self.by["jobs"][0]["d"], ["Chemistry"])
        self.assertEqual(self.by["jobs"][0]["p"], ["formal_education"])
        self.assertEqual(self.by["pd"][0]["p"], ["informal_education"])          # Earth to Sky: informal only
        self.assertTrue(self.by["funding"][0]["a"])
        self.assertEqual(self.by["grad"][0]["d"], ["Chemistry"])
        self.assertIn("equity_broadening_participation", self.by["conferences"][0]["p"])

    def test_a_board_that_fails_keeps_its_last_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            for f in FIX.iterdir():
                if "stemed-jobs" not in f.name:
                    (Path(tmp) / f.name).write_text(f.read_text())
            old = {"items": [{"s": "jobs", "t": "Yesterday's job", "u": "", "w": "", "x": "", "d": [], "a": False, "p": []}]}
            (Path(tmp) / "atlas.json").write_text(json.dumps(old))
            items, status = build.gather(tmp, TODAY)
            jobs = [s for s in status if s["source"] == "jobs"][0]
            self.assertFalse(jobs["ok"])
            self.assertEqual([i["t"] for i in items if i["s"] == "jobs"], ["Yesterday's job"])

    def test_build_writes_the_page_and_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = build.build(Path(tmp), FIX, TODAY)
            self.assertTrue((Path(tmp) / "index.html").exists())
            saved = json.loads((Path(tmp) / "atlas.json").read_text())
            self.assertEqual(len(saved["items"]), len(data["items"]))
            self.assertEqual(len(saved["topics"]), 6)
            self.assertEqual(len(saved["disciplines"]), 17)


if __name__ == "__main__":
    unittest.main()
