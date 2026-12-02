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
People and articles are tagged from their words: adjust the matching words in `stemedplus_topics.json` (topics)
or, for disciplines, the shared `stemedplus_disciplines.json` on the boards, and copy it here.

**Adding a source.** Add it to `SOURCES` and `READERS` in `stemed_atlas/sources.py`, with a reader that turns
its listings into items, and a small file in `tests/fixtures/`.

**First-time setup.** Settings → Pages → Source: GitHub Actions. The repository must be public.
