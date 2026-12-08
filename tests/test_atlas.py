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
        self.assertIn("identity_equity_belonging", tags)
        self.assertIn("assessment_evaluation_research", tags)

    def test_loose_words_do_not_count(self):
        self.assertEqual(tagging.topic_ids_for("Early Career Award; School of Education; research faculty"), [])

    def test_both_rule_files_are_valid(self):
        self.assertEqual(len(tagging.disciplines()), 17)
        self.assertEqual([t["label"] for t in tagging.topics()], [
            "Formal education", "Informal education", "Identity, equity, and belonging",
            "Assessment, evaluation, and education research"])

    def test_student_learning_goes_where_the_learning_happens(self):
        self.assertEqual(tagging.topic_ids_for("Conceptual change in undergraduate chemistry"), ["formal_education"])
        self.assertEqual(tagging.topic_ids_for("Misconceptions about tides"), ["formal_education"])      # no setting named
        self.assertEqual(tagging.topic_ids_for("Visitors' conceptual understanding at a science museum"), ["informal_education"])
        self.assertEqual(tagging.topic_ids_for("", {"digest.keywords": ["Problem solving"]}), ["formal_education"])


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.items, self.status = build.gather(FIX, TODAY)
        self.by = {}
        for it in self.items:
            self.by.setdefault(it["s"], []).append(it)

    def test_every_source_is_read(self):
        self.assertTrue(all(s["ok"] for s in self.status), self.status)
        self.assertEqual(sorted(self.by), ["articles", "awards", "conferences", "funding", "grad", "jobs", "library", "lists", "pd", "people", "projects", "sites", "talks", "tools"])

    def test_talks_projects_and_tools(self):
        talks = {t["t"]: t for t in self.by["talks"]}
        self.assertEqual(talks["Student reasoning about energy in physics labs"]["x"], "Ana Geo")
        self.assertEqual(talks["Student reasoning about energy in physics labs"]["w"], "2026-12-10")
        self.assertEqual(talks["Defense: Fieldwork and geoscience identity"]["u"], "https://youtu.be/x")   # the recording when there is one
        self.assertEqual(talks["Defense: Fieldwork and geoscience identity"]["k"], "graduate defense")
        self.assertEqual([p["t"] for p in self.by["projects"]], ["Course-based research in introductory chemistry"])   # the 2019 one is too old
        self.assertEqual(self.by["projects"][0]["x"], "State University · NSF")
        self.assertEqual(self.by["tools"][0]["d"], ["Chemistry", "Physics"])

    def test_list_posts_are_new_threads_in_public_lists(self):
        posts = self.by["lists"]
        self.assertEqual([p["t"] for p in posts], ["[Question] Clicker questions for kinematics"])   # no replies, nothing old
        self.assertEqual(posts[0]["x"], "Physics Teaching Circle")
        self.assertEqual(posts[0]["w"], "2026-11-20")
        self.assertIn("Physics", posts[0]["d"])

    def test_people_without_interests_are_left_out(self):
        self.assertEqual([p["t"] for p in self.by["people"]], ["Ana Geo", "Ben Lit"])
        ana = self.by["people"][0]
        self.assertEqual(ana["d"], ["Earth Science"])
        self.assertIn("identity_equity_belonging", ana["p"])

    def test_library_and_recent_articles(self):
        self.assertEqual([i["t"] for i in self.by["library"]], ["Yucca moth plates", "Concept inventory for introductory chemistry"])
        self.assertEqual([i["t"] for i in self.by["articles"]], ["Self-efficacy in physics labs"])   # the 2025 one is too old
        self.assertIn("identity_equity_belonging", self.by["articles"][0]["p"])

    def test_library_has_every_deposit_however_old(self):
        moth, old = self.by["library"]
        self.assertEqual(old["w"], "2019-03-04")                      # older than the Digest's 12 months
        self.assertEqual(old["d"], ["Chemistry"])
        self.assertIn("assessment_evaluation_research", old["p"])
        self.assertEqual(moth["d"], ["Bioscience"])                   # from its subcollection
        self.assertIn("identity_equity_belonging", moth["p"])     # the Digest's keyword (Self-efficacy) is kept

    def test_sites(self):
        sites = {i["t"]: i for i in self.by["sites"]}
        self.assertEqual(sorted(sites), ["Drawing-To-Assess", "Geocognition Research Lab"])   # no home site, no templates
        self.assertEqual(sites["Geocognition Research Lab"]["d"], ["Earth Science"])         # from its About page
        self.assertEqual(sites["Drawing-To-Assess"]["x"], "Using drawings to evaluate student learning")
        self.assertIn("assessment_evaluation_research", sites["Drawing-To-Assess"]["p"])
        self.assertEqual(sites["Geocognition Research Lab"]["u"], "https://geo.example.org/")

    def test_fixed_site_disciplines(self):
        from stemed_atlas import sources
        blogs = [{"name": "Geocognition Research Lab", "permalink": "https://geocognitionresearchlab.stemedplus.org/",
                  "description": {"raw": ""}, "last_activity": "2026-09-05T11:15:29"}]
        got = sources.sites(lambda u: blogs if "buddypress" in u else [])
        self.assertEqual(got[0]["d"], ["Earth Science"])

    def test_skipped_sites(self):
        from stemed_atlas import sources
        blogs = [{"name": n, "permalink": u, "description": {"raw": ""}, "last_activity": "2026-05-11T00:00:00"}
                 for n, u in [("Showcase of Possibilities", "https://stemedplusshowcase.stemedplus.org/"),
                              ("STEMEd+ Commons", "https://stemeducationplus.stemedplus.org/"),
                              ("DBER Alliance", "https://dberalliance.stemedplus.org/")]]
        got = sources.sites(lambda u: blogs if "buddypress" in u else [])
        self.assertEqual([g["t"] for g in got], ["DBER Alliance"])

    def test_board_tags_are_kept(self):
        self.assertEqual(self.by["jobs"][0]["d"], ["Chemistry"])
        self.assertEqual(self.by["jobs"][0]["p"], ["formal_education"])
        self.assertEqual(self.by["pd"][0]["p"], ["informal_education"])          # Earth to Sky: informal only
        self.assertTrue(self.by["funding"][0]["a"])
        self.assertEqual(self.by["grad"][0]["d"], ["Chemistry"])
        self.assertIn("identity_equity_belonging", self.by["conferences"][0]["p"])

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
            self.assertEqual(len(saved["topics"]), 4)
            self.assertEqual(len(saved["disciplines"]), 17)

    def test_build_draws_the_home_page_snapshot(self):
        import xml.etree.ElementTree as ET
        from stemed_atlas import snapshot
        with tempfile.TemporaryDirectory() as tmp:
            data = build.build(Path(tmp), FIX, TODAY)
            text = (Path(tmp) / "snapshot.svg").read_text()
        root = ET.fromstring(text)                                       # well-formed
        self.assertTrue(root.get("viewBox"))
        for t in data["topics"]:
            self.assertIn(t["label"].split(" ")[0], text)
        self.assertIn("Earth Science", text)
        self.assertIn(f"{len(data['items']):,} listings", text)
        self.assertEqual(snapshot.svg(data), snapshot.svg(data))      # same listings, same picture


if __name__ == "__main__":
    unittest.main()
