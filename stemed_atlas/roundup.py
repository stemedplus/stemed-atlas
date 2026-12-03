"""The monthly STEMEd+ roundup: what's new across STEMEd+ in a month, for an email to every member.

Each Atlas item carries "f", the day the Atlas first saw it (see first_seen). A month's issue collects the items
first seen in that month, sorted into sections the way academic listservs sort themselves:

    Jobs · Funding and awards · Deadlines coming up · Conferences and professional development ·
    New in the STEMEd+ Library · Across the lists · New research · New on STEMEd+

On the first run of a month, last month's issue is written and kept for good in the archive (roundups/), so items
that later leave their boards stay in it. Every run also writes a preview of the month so far. The page
(roundup.html) shows them, filters by field, and copies an issue as a list post.
"""
import calendar
import datetime as dt
from email.utils import format_datetime
from xml.sax.saxutils import escape

SITE = "https://stemedplus.github.io"
LIMIT = 15            # items shown per section; the rest are counted and linked to the board
ARTICLE_LIMIT = 10    # the Digest has many articles a month; show the newest few
DEADLINE_DAYS = 45    # "Deadlines coming up": the 45 days after the issue goes out

# Each item's "f" comes from here. These sources have a real "added" date of their own, used the first time
# the Atlas tracks first-seen dates (so the first issue isn't empty): a deposit's or article's date, the day
# People to Meet first found a member ("since"), a thread's date.
OWN_DATE = {"library": "w", "articles": "w", "lists": "w", "people": "since"}

SECTIONS = [
    # id, title, sources of new items, the board for "more"
    ("jobs", "Jobs", ["jobs"], "/stemed-jobs/"),
    ("funding", "Funding and awards", ["funding", "awards"], "/stemed-funding/"),
    ("deadlines", "Deadlines coming up", [], "/stemed-deadlines/"),
    ("events", "Conferences and professional development", ["conferences", "pd"], "/stemed-conferences/"),
    ("library", "New in the STEMEd+ Library", ["library"], "https://works.hcommons.org/collections/stemedplus/"),
    ("lists", "Across the lists", ["lists"], "/stemed-groups/"),
    ("articles", "New research", ["articles"], "/STEMEd-Digest/"),
    ("community", "New on STEMEd+", ["sites", "grad", "people"], "/stemed-collaborators/"),
]


def key(item: dict) -> str:
    return f"{item.get('s')}|{item.get('u') or item.get('t')}"


def first_seen(items: list, previous: list, today: dt.date) -> list:
    """Give every item "f". Items in the last Atlas keep theirs. If the last Atlas tracked first-seen dates,
    anything else is new today. If it didn't (the first run), items use their own added date where they have
    one, and otherwise none, so nothing already on the boards is called new."""
    tracked = any("f" in i for i in previous or [])
    before = {key(i): i.get("f") for i in previous or []}
    for item in items:
        k = key(item)
        if tracked and k in before:
            item["f"] = before[k]
        elif tracked:
            item["f"] = today.isoformat()
        else:
            own = item.get(OWN_DATE.get(item.get("s"), ""), "")
            item["f"] = own[:10] if own and own[:10] <= today.isoformat() else None
    return items


def month_bounds(month: str) -> tuple:
    y, m = map(int, month.split("-"))
    return dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1])


def label(month: str) -> str:
    return month_bounds(month)[0].strftime("%B %Y")


def _brief(i: dict) -> dict:
    return {k: i[k] for k in ("s", "t", "u", "w", "x", "d", "a") if k in i}


def issue(items: list, month: str, sent: dt.date, sources: list = None) -> dict:
    """The issue for month (YYYY-MM): items first seen in it, and deadlines in the DEADLINE_DAYS after sent."""
    start, end = month_bounds(month)
    pages = {s["id"]: s["page"] for s in sources or []}
    new = [i for i in items if i.get("f") and start.isoformat() <= i["f"] <= end.isoformat()]
    sections = []
    for sid, title, srcs, board in SECTIONS:
        if sid == "deadlines":
            last = (sent + dt.timedelta(days=DEADLINE_DAYS)).isoformat()
            picked = sorted((i for i in items if i.get("s") in ("funding", "awards", "pd")
                             and sent.isoformat() <= (i.get("w") or "") <= last), key=lambda i: i["w"])
        elif sid == "community":
            picked = [i for i in new if i.get("s") in ("sites", "grad")]
        else:
            picked = sorted((i for i in new if i.get("s") in srcs), key=lambda i: i.get("f") or "", reverse=True)
        cap = ARTICLE_LIMIT if sid == "articles" else LIMIT
        sec = {"id": sid, "title": title, "items": [_brief(i) for i in picked[:cap]], "more": max(0, len(picked) - cap),
               "board": board if board.startswith("http") else SITE + board}
        if sid == "community":
            people = [i for i in new if i.get("s") == "people"]
            sec["people"] = {"count": len(people), "some": [_brief(i) for i in people[:12]],
                             "page": pages.get("people", SITE + "/stemed-collaborators/")}
        sections.append(sec)
    return {"month": month, "label": label(month), "sent": sent.isoformat(),
            "count": sum(len(s["items"]) + s["more"] for s in sections if s["id"] != "deadlines")
            + sum(s.get("people", {}).get("count", 0) for s in sections),
            "sections": sections}


def previous_month(today: dt.date) -> str:
    first = today.replace(day=1) - dt.timedelta(days=1)
    return first.strftime("%Y-%m")


def update(archive: dict, items: list, today: dt.date, sources: list = None, tracking_since: str = "") -> tuple:
    """(archive, preview). Last month's issue is added once and then kept. No issue is made for a month that
    ended before the Atlas began tracking first-seen dates."""
    archive = dict(archive or {})
    last = previous_month(today)
    if last not in archive and (not tracking_since or month_bounds(last)[1].isoformat() >= tracking_since):
        archive[last] = issue(items, last, today.replace(day=1), sources)
    preview = issue(items, today.strftime("%Y-%m"), today, sources)
    preview["preview"] = True
    return archive, preview


def rss(archive: dict, page: str) -> str:
    """An RSS feed with one entry per issue, newest first."""
    entries = []
    for month in sorted(archive, reverse=True)[:24]:
        a = archive[month]
        when = dt.datetime.fromisoformat(a["sent"]).replace(tzinfo=dt.timezone.utc)
        summary = "; ".join(f"{s['title']}: {len(s['items']) + s['more']}" for s in a["sections"]
                            if s["items"] or s["more"])
        link = f"{page}roundup.html#{month}"
        entries.append(f"<item><title>STEMEd+ Roundup: {escape(a['label'])}</title><link>{escape(link)}</link>"
                       f"<guid>{escape(link)}</guid><pubDate>{format_datetime(when)}</pubDate>"
                       f"<description>{escape(summary or 'A quiet month.')}</description></item>")
    return ('<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel><title>STEMEd+ Roundup</title>'
            f"<link>{escape(page)}roundup.html</link><description>What's new across STEMEd+ Commons each month."
            "</description>" + "".join(entries) + "</channel></rss>\n")
