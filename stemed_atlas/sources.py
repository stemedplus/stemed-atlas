"""Read each STEMEd+ board's published data and turn its listings into Atlas items.

Every item is {"s": source id, "t": title, "u": link, "w": date or "", "x": a short detail line,
"d": [discipline labels], "p": [topic ids]}. Boards that tag disciplines and categories keep their own tags;
people and articles are tagged here with the shared rules (tagging.py).
"""
import datetime as dt
import html
import json
import re
import urllib.parse
import urllib.request

from . import tagging

BASE = "https://stemedplus.github.io"
UA = "STEMEd+ Atlas (https://github.com/stemedplus/stemed-atlas)"

# id, label shown on the page, data file, the board's own page
SOURCES = [
    ("people", "People", "/stemed-collaborators/collaborators.json", "/stemed-collaborators/"),
    ("library", "Library", "works:stemedplus", "https://works.hcommons.org/collections/stemedplus/"),
    ("articles", "New articles", "/STEMEd-Digest/items.json", "/STEMEd-Digest/"),
    ("funding", "Funding", "/stemed-funding/opportunities.json", "/stemed-funding/"),
    ("jobs", "Jobs", "/stemed-jobs/board.json", "/stemed-jobs/"),
    ("pd", "Professional development", "/stemed-professional-development/programs.json", "/stemed-professional-development/"),
    ("awards", "Awards", "/stemed-awards/awards.json", "/stemed-awards/"),
    ("conferences", "Conferences", "/stemed-conferences/conferences.json", "/stemed-conferences/"),
    ("grad", "Graduate programs", "/stem-ed-research-programs/programs.json", "/stem-ed-research-programs/"),
    ("talks", "Talks", "/stemed-talks/talks.json", "/stemed-talks/"),
    ("projects", "New funded projects", "/stemed-funded-projects/projects.json", "/stemed-funded-projects/"),
    ("tools", "Digital tools", "/stemed-digital-tools/tools.json", "/stemed-digital-tools/"),
    ("sites", "Sites", "sites:stemedplus.org", "/stemed-start-here/sites/"),
    ("lists", "List posts", "lists:stemedplus.org", "/stemed-lists/"),
]
ARTICLE_DAYS = 30   # new articles: published in the last 30 days
LIST_DAYS = 120     # list posts: new threads started in the last 120 days
PROJECT_DAYS = 365  # funded projects: awards that started in the last year (the board holds every award since 2015)

# STEMEd+ Lists: new threads in public STEMEd+ lists (groups), from stemedplus.org's activity stream. The lists
# themselves come from the Lists board; private lists are never read.
LISTS_BOARD = "/stemed-lists/groups.json"
OLD_LISTS_BOARD = "/stemed-groups/groups.json"     # the Lists board's address before it moved
ACTIVITY_API = "https://stemedplus.org/wp-json/buddypress/v1/activity"


# STEMEd+ Library: every deposit in the STEMEd+ Collection on Knowledge Commons Works and its
# subcollections, however old (the Digest keeps only the last 12 months).
WORKS_API = "https://works.hcommons.org/api/communities/"
SUBCOLLECTION_DISCIPLINES = {"entomologyeducation": ["Bioscience"], "steminagriculturaleducation": ["Agriculture"]}

# STEMEd+ Sites: the public site list from stemedplus.org (BuddyPress REST API).
SITES_API = "https://stemedplus.org/wp-json/buddypress/v1/blogs"
SITES_LEAVE_OUT = re.compile(r"^template\b", re.I)          # practice sites, not real ones
SITES_HOME = "https://stemedplus.org/"                         # the main site lists itself too
# Sites to skip, by the first part of the site address: the Showcase demo site and an older test site.
SITES_SKIP = {"stemedplusshowcase", "stemeducationplus"}
# Fixed disciplines for sites whose own words mislead the word rules, by the first part of the site address.
# geocognitionresearchlab: "geocognition" is not a shared discipline word; indigenous: "Earth and Space
# Exploration" (a school name) would add Astronomy.
SITE_DISCIPLINES = {"geocognitionresearchlab": ["Earth Science"], "indigenous": ["Earth Science"]}


def fetch(path: str) -> dict:
    req = urllib.request.Request(path if path.startswith("http") else BASE + path, headers={"User-Agent": UA})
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
        item = _item("people", p.get("name"), p.get("profile"), "", p.get("institution"),
                     tagging.discipline_labels_for(text), text=text)
        if p.get("first_seen"):
            item["since"] = str(p["first_seen"])[:10]     # when People to Meet first found them
        out.append(item)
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
    out = []
    for i in data.get("items") or []:
        item = _item("jobs", i.get("t"), i.get("url"), i.get("dl") or i.get("pub"), i.get("org"),
                     i.get("disc") or [], categories={"jobs.aud": [i.get("aud")] if isinstance(i.get("aud"), str) else i.get("aud") or []})
        if i.get("dl"):
            item["due"] = str(i["dl"])[:10]          # "w" is the deadline or, without one, the posting date
        out.append(item)
    return out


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
    out = []
    for m in data.get("meetings") or []:
        item = _item("conferences", m.get("name"), m.get("url"), m.get("start"),
                     ", ".join(x for x in (_s(m.get("city")), _s(m.get("country"))) if x),
                     m.get("disciplines") or [], m.get("all_fields"),
                     " ".join([_s(m.get("name")), summaries.get(m.get("series"), "")]))
        if m.get("end"):
            item["end"] = str(m["end"])[:10]
        out.append(item)
    return out


def grad(data: dict) -> list:
    names = data.get("disciplines") or {}
    return [_item("grad", f"{_s(i.get('institution'))}: {_s(i.get('home_department'))}".strip(": "), i.get("url"), "",
                  ", ".join(i.get("degree_types") or []), [names.get(d, d) for d in i.get("disciplines") or []],
                  text=_s(i.get("home_department")), categories={"grad_programs": ["all"]})
            for i in data.get("programs") or []]


def talks(data: dict) -> list:
    out = []
    for i in data.get("items") or []:
        names = ", ".join(_s(sp.get("name")) for sp in i.get("speakers") or [] if sp.get("name"))
        item = _item("talks", i.get("title"), i.get("recording") or i.get("page"), i.get("start"),
                     names or i.get("series_name") or i.get("host"), i.get("disciplines") or [],
                     text=" ".join(_s(i.get(k)) for k in ("title", "summary")))
        if i.get("kind"):
            item["k"] = _s(i["kind"])
        out.append(item)
    return out


def projects(data: dict, today: dt.date) -> list:
    since = (today - dt.timedelta(days=PROJECT_DAYS)).isoformat()
    return [_item("projects", i.get("title"), i.get("url"), i.get("start"),
                  " · ".join(x for x in (_s(i.get("institution")), _s(i.get("agency"))) if x),
                  i.get("disciplines") or [], text=" ".join(_s(i.get(k)) for k in ("title", "summary")))
            for i in data.get("items") or [] if str(i.get("start") or "") >= since]


def tools(data: dict) -> list:
    return [_item("tools", i.get("title"), i.get("url"), "", i.get("maker"), i.get("disciplines") or [],
                  i.get("all_fields"), " ".join(_s(i.get(k)) for k in ("title", "summary")))
            for i in data.get("items") or []]


def _clean(v) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", _s(v) if not isinstance(v, dict) or "rendered" not in v else v["rendered"])).split())


def _works_pages(get, slug: str) -> list:
    hits, page = [], 1
    while True:
        data = get(f"{WORKS_API}{slug}/records?" + urllib.parse.urlencode({"size": 100, "page": page, "sort": "newest"}))
        batch = data["hits"]["hits"]
        hits.extend(batch)
        if not batch or len(hits) >= data["hits"]["total"]:
            return hits
        page += 1


def library(get, digest_data=None) -> list:
    """Every deposit in the STEMEd+ Collection and its subcollections. Deposits the Digest also lists keep
    the Digest's keywords; older ones are tagged from their title, keywords, subjects and subcollection."""
    subs = get(f"{WORKS_API}stemedplus/subcommunities?size=100")["hits"]["hits"]
    subs_by_id = {h["id"]: {"slug": h["slug"], "title": _s((h.get("metadata") or {}).get("title"))} for h in subs}
    seen = {}
    for slug in ["stemedplus"] + [v["slug"] for v in subs_by_id.values()]:
        for hit in _works_pages(get, slug):
            seen.setdefault(hit["id"], hit)
    digest_by_id, labels = {}, {}
    if digest_data:
        labels = {k["id"]: k["label"] for k in digest_data.get("keywords") or [] if isinstance(k, dict)}
        digest_by_id = {i.get("id"): i for i in digest_data.get("items") or [] if i.get("source") == "commons"}
    out = []
    for hit in sorted(seen.values(), key=lambda h: h.get("created", ""), reverse=True):
        md = hit.get("metadata") or {}
        in_subs = [subs_by_id[c] for c in ((hit.get("parent") or {}).get("communities") or {}).get("ids") or [] if c in subs_by_id]
        tags = list((hit.get("custom_fields") or {}).get("kcr:user_defined_tags") or [])
        subjects = [_s(x.get("subject")) for x in md.get("subjects") or []]
        title = _clean(md.get("title"))
        text = " ".join([title] + tags + subjects)
        discs = tagging.discipline_labels_for(text)           # subcollections give disciplines from their own list
        for x in in_subs:
            discs += SUBCOLLECTION_DISCIPLINES.get(x["slug"], [])
        d = digest_by_id.get(f"kcworks:{hit['id']}")
        kws = [labels.get(k, k) for k in (d or {}).get("keywords") or []]
        if d:
            discs += d.get("disciplines") or []
        doi = ((hit.get("pids") or {}).get("doi") or {}).get("identifier", "")
        url = (hit.get("links") or {}).get("self_html") or (f"https://doi.org/{doi}" if doi else "")
        kind = _s(((md.get("resource_type") or {}).get("title") or {}).get("en"))
        out.append(_item("library", title, url, md.get("publication_date") or hit.get("created", ""), kind,
                         discs, text=" ".join([text] + kws), categories={"digest.keywords": kws} if kws else None))
    return out


def sites(get) -> list:
    """STEMEd+ Sites, tagged from each site's name, tagline, and the titles and summaries of its pages and posts."""
    out = []
    for b in get(SITES_API + "?per_page=100"):
        name, link = _clean(b.get("name")), b.get("permalink") or ""
        host = urllib.parse.urlparse(link).hostname or ""
        if not link or link.rstrip("/") == SITES_HOME.rstrip("/") or SITES_LEAVE_OUT.search(name) \
                or host.split(".")[0] in SITES_SKIP:
            continue
        tagline = _clean((b.get("description") or {}).get("raw") or b.get("description"))
        words = [name, tagline]
        for kind in ("pages", "posts"):
            try:
                for x in get(f"{link.rstrip('/')}/wp-json/wp/v2/{kind}?per_page=20&_fields=title,excerpt"):
                    words += [_clean(x.get("title")), _clean(x.get("excerpt"))[:400]]
            except Exception:
                pass                                            # a site without a readable API still shows by name
        text = " ".join(w for w in words if w)
        discs = SITE_DISCIPLINES.get(host.split(".")[0]) or tagging.discipline_labels_for(text)
        short = tagline if len(tagline) <= 140 else tagline[:140].rsplit(" ", 1)[0].rstrip(",;:.") + "…"
        out.append(_item("sites", name, link, b.get("last_activity", ""), short or "Site on STEMEd+ Commons",
                         discs, text=text))
    return out


def _anchor_texts(markup: str) -> list:
    return [(href, _clean(text)) for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', markup or "", re.S)]


def lists(get, today: dt.date) -> list:
    """New threads in public STEMEd+ lists, from the last LIST_DAYS days."""
    out, cutoff = [], (today - dt.timedelta(days=LIST_DAYS)).isoformat()
    try:
        board = get(LISTS_BOARD)
    except Exception:
        board = get(OLD_LISTS_BOARD)
    for g in (board.get("groups") or []):
        if g.get("status") != "public" or not g.get("id"):
            continue
        try:
            acts = get(f"{ACTIVITY_API}?group_id={g['id']}&per_page=20")
        except Exception:
            continue                                        # one list not answering doesn't stop the others
        for a in acts if isinstance(acts, list) else []:
            if a.get("type") != "bbp_topic_create" or str(a.get("date", ""))[:10] < cutoff:
                continue
            action = (a.get("title") or "") if isinstance(a.get("title"), str) else _s(a.get("title"))
            anchors = _anchor_texts(action)
            topic = next((t for h, t in anchors if "/topic/" in h), "") or (anchors[1][1] if len(anchors) > 1 else "")
            body = _clean((a.get("content") or {}).get("rendered") if isinstance(a.get("content"), dict) else a.get("content"))
            title = topic or body[:90] or "New thread"
            text = f"{title} {body}"
            out.append(_item("lists", title, a.get("link") or g.get("url"), a.get("date", ""), g.get("name"),
                             (g.get("d") or []) + tagging.discipline_labels_for(text), text=text))
    return out


READERS = {"people": people, "funding": funding, "jobs": jobs, "pd": pd, "awards": awards,
           "conferences": conferences, "grad": grad, "talks": talks, "tools": tools}
