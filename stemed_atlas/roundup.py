"""The monthly STEMEd+ roundup: what's new across STEMEd+ in a month, for an email to every member.

An issue has two parts, sorted the way academic listservs sort themselves:

    Coming up (the two months after the issue goes out; for the December issue, January and February):
        Funding and award deadlines · Jobs closing (and new jobs open until filled) · Conferences and
        professional development starting
    Looking back (the issue's own month):
        Conferences that took place · New in the STEMEd+ Library · Across the lists · New research ·
        New on STEMEd+ (new sites, graduate programs, and members)

"New" uses "f", the day the Atlas first saw an item (see first_seen).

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
HAPPENED_LIMIT = 8    # conferences that took place: a short line, not a full list

# Each item's "f" comes from here. These sources have a real "added" date of their own, used the first time
# the Atlas tracks first-seen dates (so the first issue isn't empty): a deposit's or article's date, the day
# People to Meet first found a member ("since"), a thread's date.
OWN_DATE = {"library": "w", "articles": "w", "lists": "w", "people": "since"}

# An issue has two parts. "Coming up" looks ahead over the two months after the issue goes out (for the
# December issue, sent January 1: January and February). "Looking back" covers the issue's own month.
SECTIONS = [
    # id, part, title, the board for "more"
    ("deadlines", "ahead", "Funding and award deadlines", "/stemed-deadlines/"),
    ("jobs", "ahead", "Jobs", "/stemed-jobs/"),
    ("events", "ahead", "Conferences and professional development", "/stemed-conferences/"),
    ("talks", "ahead", "Talks and seminars", "/stemed-talks/"),
    ("happened", "back", "Conferences that took place", "/stemed-conferences/"),
    ("library", "back", "New in the STEMEd+ Library", "https://works.hcommons.org/collections/stemedplus/"),
    ("lists", "back", "Across the lists", "/stemed-lists/"),
    ("articles", "back", "New research", "/STEMEd-Digest/"),
    ("projects", "back", "Newly funded projects", "/stemed-funded-projects/"),
    ("community", "back", "New on STEMEd+", "/stemed-collaborators/"),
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
    return {k: i[k] for k in ("s", "t", "u", "w", "x", "d", "a", "due", "end") if k in i}


def ahead_window(sent: dt.date) -> tuple:
    """From the day the issue goes out to the end of the following month."""
    nxt = (sent.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    return sent, month_bounds(nxt.strftime("%Y-%m"))[1]


def _months_label(a: dt.date, b: dt.date) -> str:
    return a.strftime("%B") if a.month == b.month else f"{a.strftime('%B')} and {b.strftime('%B')}"


def issue(items: list, month: str, sent: dt.date, sources: list = None) -> dict:
    """The issue for month (YYYY-MM), sent on sent: what's coming up after sent, and what happened in month."""
    start, end = month_bounds(month)
    a0, a1 = ahead_window(sent)
    pages = {s["id"]: s["page"] for s in sources or []}
    within = lambda d, lo, hi: bool(d) and lo.isoformat() <= d[:10] <= hi.isoformat()
    new = [i for i in items if within(i.get("f") or "", start, end)]
    by_date = lambda xs, k="w": sorted(xs, key=lambda i: (i.get(k) or "9999", i.get("t", "")))
    picks = {
        # Deadlines in the window; funding and awards new this month with no deadline come after, as "no deadline".
        "deadlines": by_date(i for i in items if i.get("s") in ("funding", "awards") and within(i.get("w"), a0, a1))
                     + [i for i in new if i.get("s") in ("funding", "awards") and not i.get("w")],
        # Jobs closing in the window, then jobs posted this month with no deadline ("open until filled").
        "jobs": by_date((i for i in items if i.get("s") == "jobs" and within(i.get("due"), a0, a1)), "due")
                + [i for i in new if i.get("s") == "jobs" and not i.get("due")],
        "events": by_date(i for i in items if i.get("s") in ("conferences", "pd") and within(i.get("w"), a0, a1)),
        "talks": by_date(i for i in items if i.get("s") == "talks" and within(i.get("w"), a0, a1)),
        "projects": sorted((i for i in items if i.get("s") == "projects" and within(i.get("w"), start, end)),
                           key=lambda i: i.get("w") or "", reverse=True),
        "happened": by_date(i for i in items if i.get("s") == "conferences" and within(i.get("w"), start, end)),
        "library": sorted((i for i in new if i.get("s") == "library"), key=lambda i: i.get("f") or "", reverse=True),
        "lists": sorted((i for i in new if i.get("s") == "lists"), key=lambda i: i.get("f") or "", reverse=True),
        "articles": sorted((i for i in new if i.get("s") == "articles"), key=lambda i: i.get("f") or "", reverse=True),
        "community": [i for i in new if i.get("s") in ("sites", "grad", "tools")],
    }
    sections = []
    for sid, part, title, board in SECTIONS:
        picked = picks[sid]
        cap = ARTICLE_LIMIT if sid == "articles" else HAPPENED_LIMIT if sid == "happened" else LIMIT
        sec = {"id": sid, "part": part, "title": title, "items": [_brief(i) for i in picked[:cap]],
               "more": max(0, len(picked) - cap), "board": board if board.startswith("http") else SITE + board}
        if sid == "community":
            people = [i for i in new if i.get("s") == "people"]
            sec["people"] = {"count": len(people), "some": [_brief(i) for i in people[:12]],
                             "page": pages.get("people", SITE + "/stemed-collaborators/")}
        sections.append(sec)
    return {"month": month, "label": label(month), "sent": sent.isoformat(),
            "ahead": {"from": a0.isoformat(), "to": a1.isoformat(), "label": _months_label(a0, a1)},
            "back": start.strftime("%B"),
            "count": sum(len(s["items"]) + s["more"] for s in sections) + sections[-1]["people"]["count"],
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
