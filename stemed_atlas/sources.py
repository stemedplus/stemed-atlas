"""Read each STEMEd+ board's published data and turn its listings into Atlas items.

Every item is {"s": source id, "t": title, "u": link, "w": date or "", "x": a short detail line,
"d": [discipline labels], "p": [topic ids]}. Boards that tag disciplines and categories keep their own tags;
people and articles are tagged here with the shared rules (tagging.py).
"""
import datetime as dt
import json
import urllib.request

from . import tagging

BASE = "https://stemedplus.github.io"
UA = "STEMEd+ Atlas (https://github.com/stemedplus/stemed-atlas)"

# id, label shown on the page, data file, the board's own page
SOURCES = [
    ("people", "People", "/stemed-collaborators/collaborators.json", "/stemed-collaborators/"),
    ("library", "Library", "/STEMEd-Digest/items.json", "https://works.hcommons.org/collections/stemedplus/"),
    ("articles", "New articles", "/STEMEd-Digest/items.json", "/STEMEd-Digest/"),
    ("funding", "Funding", "/stemed-funding/opportunities.json", "/stemed-funding/"),
    ("jobs", "Jobs", "/stemed-jobs/board.json", "/stemed-jobs/"),
    ("pd", "Professional development", "/stemed-professional-development/programs.json", "/stemed-professional-development/"),
    ("awards", "Awards", "/stemed-awards/awards.json", "/stemed-awards/"),
    ("conferences", "Conferences", "/stemed-conferences/conferences.json", "/stemed-conferences/"),
    ("grad", "Graduate programs", "/stem-ed-research-programs/programs.json", "/stem-ed-research-programs/"),
]
ARTICLE_DAYS = 30   # new articles: published in the last 30 days


def fetch(path: str) -> dict:
    req = urllib.request.Request(BASE + path, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def _s(v) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return v.get("name") or v.get("label") or ""
    return ""


def _item(source, title, url, when="", detail="", discs=(), all_fields=False, text="", categories=None):
    discs = [d for d in discs if d]
    return {"s": source, "t": _s(title).strip(), "u": url or "", "w": str(when or "")[:10], "x": _s(detail).strip(),
            "d": sorted(set(discs)), "a": bool(all_fields),
            "p": tagging.topic_ids_for(text, categories)}


def people(data: dict) -> list:
    out = []
    for p in data.get("people") or []:
        words = (p.get("interests") or []) + (p.get("offers") or []) + (p.get("needs") or [])
        if not words:
            continue
        text = "; ".join(words)
        out.append(_item("people", p.get("name"), p.get("profile"), "", p.get("institution"),
                         tagging.discipline_labels_for(text), text=text))
    return out


def digest(data: dict, today: dt.date) -> list:
    labels = {k["id"]: k["label"] for k in data.get("keywords") or [] if isinstance(k, dict)}
    since = (today - dt.timedelta(days=ARTICLE_DAYS)).isoformat()
    out = []
    for i in data.get("items") or []:
        kws = [labels.get(k, k) for k in i.get("keywords") or []]
        text = " ".join([_s(i.get("title"))] + kws)
        if i.get("source") == "commons":
            out.append(_item("library", i.get("title"), i.get("url"), i.get("published"), i.get("kind"),
                             i.get("disciplines") or [], text=text, categories={"digest.keywords": kws}))
        elif str(i.get("published") or "") >= since:
            out.append(_item("articles", i.get("title"), i.get("url"), i.get("published"), i.get("venue"),
                             i.get("disciplines") or [], text=text, categories={"digest.keywords": kws}))
    return out


def funding(data: dict) -> list:
    return [_item("funding", i.get("title"), i.get("url"), i.get("deadline"), i.get("sponsor"),
                  i.get("disciplines") or [], i.get("all_fields"),
                  " ".join(_s(i.get(k)) for k in ("title", "summary")), {"funding.kinds": i.get("kinds") or []})
            for i in data.get("items") or []]


def jobs(data: dict) -> list:
    # Jobs use their audience categories only: nearly every ad ends with an equal opportunity statement.
    return [_item("jobs", i.get("t"), i.get("url"), i.get("dl") or i.get("pub"), i.get("org"),
                  i.get("disc") or [], categories={"jobs.aud": [i.get("aud")] if isinstance(i.get("aud"), str) else i.get("aud") or []})
            for i in data.get("items") or []]


def pd(data: dict) -> list:
    return [_item("pd", i.get("name"), i.get("url"), i.get("next"), i.get("providers") and ", ".join(map(_s, i["providers"])),
                  i.get("disciplines") or [], i.get("all_fields"), categories={"pd.audiences": i.get("audiences") or []})
            for i in data.get("programs") or []]


def awards(data: dict) -> list:
    return [_item("awards", i.get("title"), i.get("url"), i.get("deadline"), i.get("sponsor"),
                  i.get("disciplines") or [], i.get("all_fields"),
                  " ".join(_s(i.get(k)) for k in ("title", "summary")), {"awards.recognizes": i.get("recognizes") or []})
            for i in data.get("items") or []]


def conferences(data: dict) -> list:
    summaries = {s.get("series"): _s(s.get("summary")) for s in data.get("series") or []}
    return [_item("conferences", m.get("name"), m.get("url"), m.get("start"),
                  ", ".join(x for x in (_s(m.get("city")), _s(m.get("country"))) if x),
                  m.get("disciplines") or [], m.get("all_fields"),
                  " ".join([_s(m.get("name")), summaries.get(m.get("series"), "")]))
            for m in data.get("meetings") or []]


def grad(data: dict) -> list:
    names = data.get("disciplines") or {}
    return [_item("grad", f"{_s(i.get('institution'))}: {_s(i.get('home_department'))}".strip(": "), i.get("url"), "",
                  ", ".join(i.get("degree_types") or []), [names.get(d, d) for d in i.get("disciplines") or []],
                  text=_s(i.get("home_department")), categories={"grad_programs": ["all"]})
            for i in data.get("programs") or []]


READERS = {"people": people, "funding": funding, "jobs": jobs, "pd": pd, "awards": awards,
           "conferences": conferences, "grad": grad}
