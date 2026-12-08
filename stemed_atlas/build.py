"""Build the STEMEd+ Atlas: gather every board's listings, tag them, and write the page and atlas.json.

    python -m stemed_atlas --out output              # read the live boards
    python -m stemed_atlas --out output --from DIR    # read saved board files instead (for tests and offline work)

If a board can't be read, its items from the last published atlas.json are kept, so one board being down
never empties its part of the Atlas.
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

from . import roundup, snapshot, sources, tagging

ROOT = Path(__file__).resolve().parent.parent
SITE_URL = "https://stemedplus.github.io/stemed-atlas/"
DIGEST = "/STEMEd-Digest/items.json"


def fixture_name(path: str) -> str:
    """Saved-file name for a board path (stemed-jobs/board.json -> stemed-jobs__board.json) or a full API URL."""
    if path.startswith("http"):
        return re.sub(r"[^A-Za-z0-9.-]+", "_", path.split("://", 1)[1]).strip("_") + ".json"
    return path.strip("/").replace("/", "__")


def _reader(from_dir):
    if from_dir:
        base = Path(from_dir)
        return lambda path: json.loads((base / fixture_name(path)).read_text(encoding="utf-8"))
    return sources.fetch


def _published(from_dir, name: str) -> dict:
    """A file from the last published Atlas (atlas.json, roundups.json), or {} if there isn't one."""
    try:
        return json.loads((Path(from_dir) / name).read_text(encoding="utf-8")) if from_dir else sources.fetch("/stemed-atlas/" + name)
    except Exception:
        return {}


def _previous(from_dir) -> dict:
    """Items of the last published Atlas, by source, to fall back on."""
    by = {}
    for it in _published(from_dir, "atlas.json").get("items") or []:
        by.setdefault(it.get("s"), []).append(it)
    return by


def _cached(cache, read, path):
    if path not in cache:
        cache[path] = read(path)
    return cache[path]


def gather(from_dir=None, today: dt.date = None) -> tuple:
    today = today or dt.date.today()
    read = _reader(from_dir)
    cache, items, status = {}, [], []
    previous = None
    for sid, label, path, page in sources.SOURCES:
        try:
            if sid == "library":
                try:
                    digest_data = _cached(cache, read, DIGEST)
                except Exception:                                # the Library still loads without the Digest's tags
                    digest_data = None
                got = sources.library(read, digest_data)
            elif sid == "sites":
                got = sources.sites(read)
            elif sid == "lists":
                got = sources.lists(read, today)
            elif sid == "projects":
                got = sources.projects(_cached(cache, read, path), today)
            elif sid == "articles":
                got = [i for i in sources.digest(_cached(cache, read, path), today) if i["s"] == sid]
            else:
                got = sources.READERS[sid](_cached(cache, read, path))
            items.extend(got)
            status.append({"source": sid, "ok": True, "items": len(got)})
        except Exception as e:                                   # keep yesterday's items for this board
            if previous is None:
                previous = _previous(from_dir)
            kept = previous.get(sid, [])
            items.extend(kept)
            status.append({"source": sid, "ok": False, "items": len(kept), "error": f"{type(e).__name__}: {e}"[:200]})
    return items, status


def atlas(items: list, status: list, now: dt.datetime = None) -> dict:
    now = now or dt.datetime.now(dt.timezone.utc)
    return {
        "about": "STEMEd+ Atlas: listings from every STEMEd+ board, by the 17 shared disciplines and 4 topics. "
                 "Updated daily. Each item links to its own page.",
        "generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "page": SITE_URL,
        "disciplines": [{"id": d["id"], "label": d["label"]} for d in tagging.disciplines()],
        "topics": [{"id": t["id"], "label": t["label"], "definition": t["definition"]} for t in tagging.topics()],
        "sources": [{"id": sid, "label": label, "page": page if page.startswith("http") else sources.BASE + page}
                    for sid, label, _, page in sources.SOURCES],
        "status": status,
        "items": items,
    }


def build(out: Path, from_dir=None, today: dt.date = None) -> dict:
    today = today or dt.date.today()
    items, status = gather(from_dir, today)
    last = _published(from_dir, "atlas.json")
    roundup.first_seen(items, last.get("items") or [], today)
    data = atlas(items, status)
    data["tracking_since"] = last.get("tracking_since") or today.isoformat()   # when first-seen dates began
    out.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "site").iterdir():
        if f.is_file():
            shutil.copyfile(f, out / f.name)
    (out / "atlas.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "snapshot.svg").write_text(snapshot.svg(data), encoding="utf-8")       # for the stemedplus.org home page
    # The monthly roundup: last month's issue is added once and kept; the month so far is a preview.
    old = _published(from_dir, "roundups.json")
    issues, preview = roundup.update(old.get("issues") or {}, items, today, data["sources"], data["tracking_since"])
    (out / "roundups.json").write_text(json.dumps({"generated": data["generated"], "page": SITE_URL + "roundup.html",
                                                   "disciplines": [d["label"] for d in tagging.disciplines()],
                                                   "preview": preview, "issues": issues},
                                                  ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "roundup.xml").write_text(roundup.rss(issues, SITE_URL), encoding="utf-8")
    print(f"Roundup: {len(issues)} issue(s); {preview['label']} so far has {preview['count']} new items")
    for s in status:
        print(f"{s['source']:12} {'ok ' if s['ok'] else 'OLD'} {s['items']:6} items" + ("" if s["ok"] else "  " + s["error"]))
    print(f"Wrote {len(items)} items to {out / 'atlas.json'}")
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="output", help="folder to write the page into")
    ap.add_argument("--from", dest="from_dir", help="read saved board files from this folder instead of the web")
    args = ap.parse_args(argv)
    data = build(Path(args.out), args.from_dir)
    return 0 if data["items"] else 1


if __name__ == "__main__":
    sys.exit(main())
