# Runbook: STEMEd+ Atlas

| | |
|---|---|
| **What it is** | One page that shows every STEMEd+ board's listings by discipline and topic |
| **Page** | https://stemedplus.github.io/stemed-atlas/ (data: `atlas.json`) |
| **Updates** | Daily at 11:41 UTC, after the boards update; also on every merge to main |
| **Run now** | Actions → Update and publish → Run workflow |
| **What it holds** | `stemed_atlas/` (reads and tags), `site/index.html` (the page), `stemedplus_disciplines.json`, `stemedplus_topics.json` |

**A board shows OLD in the run log.** That board's data couldn't be read, so yesterday's listings for it
were kept. Check the board's own page and its Actions; the Atlas catches up on the next run.

**Something is in the wrong square.** Board listings use the board's own tags, so fix it on the board.
People, articles, Library deposits, and Sites are tagged from their words: adjust the matching words in `stemedplus_topics.json` (topics)
or, for disciplines, the shared `stemedplus_disciplines.json` on the boards, and copy it here.

**A site is missing or shouldn't show.** Sites come from stemedplus.org's site list. Sites whose names start
with "Template", the main stemedplus.org site, and the sites in `SITES_SKIP` (the Showcase site and the older
stemeducationplus site) are left out (`SITES_LEAVE_OUT`, `SITES_HOME`, `SITES_SKIP` in
`stemed_atlas/sources.py`). To skip another site, add the first part of its address to `SITES_SKIP`. If a site lands under the wrong discipline, add it to `SITE_DISCIPLINES` there.

**A Library deposit is missing.** The Atlas reads the STEMEd+ Collection and every subcollection on Knowledge
Commons Works, so new subcollections are picked up on their own. Check that the deposit is in the collection.

**The home page picture.** Every build also writes `snapshot.svg`, a still picture of the map that the
stemedplus.org home page shows (Find section) with a plain image tag, so it updates daily on its own. Its layout
is in `stemed_atlas/snapshot.py`; a small discipline's label is left out if it would overlap another.

**Links into the Atlas.** `#d=Physics`, `#p=informal_education` and `#s=jobs,funding` (boards to show) can be
joined with `&`, for example `#p=formal_education&s=pd,funding,awards`. The home page's "Jump to resources
for" lists use these.

**Adding a source.** Add it to `SOURCES` and `READERS` in `stemed_atlas/sources.py`, with a reader that turns
its listings into items, and a small file in `tests/fixtures/`.

**First-time setup.** Settings → Pages → Source: GitHub Actions. The repository must be public.
