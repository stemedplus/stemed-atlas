# STEMEd+ Atlas

Everything on STEMEd+ Commons in one view, by discipline and topic:
**https://stemedplus.github.io/stemed-atlas/**

Every day the Atlas reads the data each STEMEd+ board already publishes, tags every listing with the
17 shared STEMEd+ disciplines and the 4 STEMEd+ topics, and shows them as a grid (disciplines × topics) and a
map. Picking a square, a discipline, or a topic lists the people and resources in it, each linking to its own page.

Each run also publishes `snapshot.svg`, a still picture of the map for the stemedplus.org home page.
Links can open the Atlas with a choice already made: `#d=` a discipline, `#p=` a topic id, `#s=` the boards to
show (comma-separated source ids), joined with `&`.

## What it reads

| Source | From | How it is tagged |
|---|---|---|
| People | Find Collaborators (`collaborators.json`) | Disciplines and topics from their academic interests |
| Library | Every deposit in the STEMEd+ Collection and its subcollections, however old, from the Knowledge Commons Works API | Disciplines from titles, keywords, subjects, and subcollections; the Digest's keywords too for deposits from the last 12 months |
| New articles | Digest articles, preprints, and dissertations from the last 30 days (`STEMEd-Digest/items.json`) | Disciplines from the Digest; topics from keywords and titles |
| Funding | `stemed-funding/opportunities.json` | Disciplines from the board; topics from its kinds, then title and summary |
| Jobs | `stemed-jobs/board.json` | Disciplines from the board; topics from audiences only |
| Professional development | `stemed-professional-development/programs.json` | Disciplines from the board; topics from audiences only |
| Awards | `stemed-awards/awards.json` | Disciplines from the board; topics from "recognizes", then title and summary |
| Conferences | `stemed-conferences/conferences.json` | Disciplines from the board; topics from name and series summary |
| Graduate programs | `stem-ed-research-programs/programs.json` | Disciplines from the board; all are Assessment, evaluation, and education research |
| Talks | `stemed-talks/talks.json` | Every talk on the board, upcoming and recorded; disciplines from the board; topics from title and abstract |
| New funded projects | `stemed-funded-projects/projects.json` | Awards that started in the last year (`PROJECT_DAYS`); the board itself holds every award since 2015 |
| Digital tools | `stemed-digital-tools/tools.json` | Disciplines from the board (none means every field); topics from name and summary |
| List posts | New threads in public STEMEd+ lists from the last 120 days: the lists from the Lists board (`stemed-lists/groups.json`), their threads from stemedplus.org's activity stream. Private lists are never read | The list's disciplines, plus disciplines and topics from the thread's title and text |
| Sites | STEMEd+ Sites, from stemedplus.org's public site list (BuddyPress API); the main site, template sites, and a few demo sites are left out | From each site's name, tagline, and page and post titles and summaries (WordPress API); a few sites have fixed disciplines (`SITE_DISCIPLINES`) |

Listings with no discipline, or tagged for all fields, sit in the **Across fields** row.

## Monthly roundup

**https://stemedplus.github.io/stemed-atlas/roundup.html**

Each month's issue goes to every member (posted to the all-members list). It has two parts:

- **Coming up**, the two months after the issue goes out (the December issue, sent January 1, covers January and
  February): funding and award deadlines (plus new funding with no deadline), jobs closing (plus new jobs open
  until filled), conferences and professional development starting, and talks and seminars.
- **Looking back** at the issue's month: a one-line summary of conferences that took place, new in the STEMEd+
  Library, new threads across the lists, new research (from the Digest), newly funded projects, and new sites, graduate programs, digital tools, and
  members.

- **What's new.** Every item carries `f`, the day the Atlas first saw it, kept from day to day in `atlas.json`.
  On the first run, items with an "added" date of their own (Library deposits, articles, list threads, members)
  use it; everything else has none, so nothing already on the boards is called new. `tracking_since` says when
  first-seen dates began.
- **Issues.** On the first run of a month, last month's issue is written to `roundups.json` and kept for good; a
  preview of the month so far is rewritten every day. `roundup.xml` is an RSS feed of the issues.
- **The page** picks an issue, filters it by field (for a field's own list), takes an optional opening note, and
  copies the issue as a plain-text list post or as formatted HTML.

Code: `stemed_atlas/roundup.py` (issues), `site/roundup.html` and `site/roundup.js` (the page).

## The rules

- `stemedplus_disciplines.json`: the 17 disciplines every STEMEd+ board shares (a copy; the boards keep it
  in step). Its matching words tag people.
- `stemedplus_topics.json`: the 4 topics (Formal education; Informal education; Identity, equity, and
  belonging; Assessment, evaluation, and education research). Each lists the board categories that count
  toward it and its matching words. Student learning is not a topic of its own: its words and keywords
  (`student_learning`) place a listing in Informal education when it matches Informal's words, and in
  Formal education otherwise.

To change what counts, edit those files and run the tests.

## Running it

    python -m unittest discover -s tests -t .
    python -m stemed_atlas --out output                       # reads the live boards
    python -m stemed_atlas --out output --from tests/fixtures  # reads the saved test files

If a board can't be read, its listings from yesterday's `atlas.json` are kept. `atlas.json` is public, for
other pages (such as a snapshot on stemedplus.org) to use.
