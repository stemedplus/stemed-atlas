"""Draw a still picture of the Atlas map (snapshot.svg) for the stemedplus.org home page.

The home page shows it with a plain <img>, so it updates every day without editing WordPress. The layout
follows the live map: topics sit on a ring and each discipline settles between the topics it shares the most
listings with. It is worked out here with a small, repeatable force layout, so the picture only changes
when the listings change.
"""
import math
from xml.sax.saxutils import escape

ACROSS = "Across fields"
RX, RY, LINK = 680, 440, 422      # topic ring size and resting link length, in map units
FONT = "Manrope, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
GREEN, RUST, INK = "#014704", "#993319", "#0f1a0f"


def _counts(data: dict):
    dc, pc, lc = {}, {}, {}
    for it in data["items"]:
        rows = it["d"] or [ACROSS]
        for p in it["p"]:
            pc[p] = pc.get(p, 0) + 1
        for d in rows:
            dc[d] = dc.get(d, 0) + 1
            for p in it["p"]:
                lc[(d, p)] = lc.get((d, p), 0) + 1
    return dc, pc, lc


def layout(data: dict) -> tuple:
    """Nodes ({kind, id, label, n, r, x, y}) and links ({d, p, n, w}), placed by a small force layout."""
    dc, pc, lc = _counts(data)
    topics = data["topics"]
    nodes = [{"kind": "topic", "id": t["id"], "label": t["label"], "n": pc.get(t["id"], 0)} for t in topics]
    labels = [d["label"] for d in data["disciplines"]] + [ACROSS]
    nodes += [{"kind": "disc", "id": d, "label": d, "n": dc[d]} for d in labels if dc.get(d)]
    max_n = max([n["n"] for n in nodes] + [1])
    for n in nodes:
        n["r"] = (20 + 26 * math.sqrt(n["n"] / max_n)) if n["kind"] == "topic" else (8 + 22 * math.sqrt(n["n"] / max_n))
    by_id = {(n["kind"], n["id"]): n for n in nodes}
    max_l = max(list(lc.values()) + [1])
    links = [{"d": by_id[("disc", d)], "p": by_id[("topic", p)], "n": k, "w": k / max_l}
             for (d, p), k in sorted(lc.items()) if ("disc", d) in by_id and ("topic", p) in by_id]

    for i, n in enumerate(nodes):                        # topics fixed on a ring, starting at the top
        if n["kind"] == "topic":
            a = -math.pi / 2 + 2 * math.pi * i / len(topics)
            n["x"], n["y"], n["fixed"] = RX * math.cos(a), RY * math.sin(a), True
    discs = [n for n in nodes if n["kind"] == "disc"]
    for i, n in enumerate(discs):                         # start each discipline near its topics, spread a little
        ws = [(l["w"], l["p"]) for l in links if l["d"] is n]
        tot = sum(w for w, _ in ws) or 1
        a = 2 * math.pi * i / max(1, len(discs))
        n["x"] = 0.5 * sum(w * p["x"] for w, p in ws) / tot + 60 * math.cos(a)
        n["y"] = 0.5 * sum(w * p["y"] for w, p in ws) / tot + 60 * math.sin(a)
        n["vx"] = n["vy"] = 0.0

    alpha = 1.0
    for _ in range(400):
        for l in links:                                   # springs toward the topics
            d, p = l["d"], l["p"]
            dx, dy = p["x"] - d["x"], p["y"] - d["y"]
            dist = math.hypot(dx, dy) or 1
            k = (dist - LINK) / dist * alpha * (0.02 + 0.3 * l["w"])
            d["vx"] += dx * k
            d["vy"] += dy * k
        for i, a_ in enumerate(nodes):                     # push apart, and keep circles from overlapping
            for b in nodes[i + 1:]:
                dx, dy = b["x"] - a_["x"], b["y"] - a_["y"]
                d2 = dx * dx + dy * dy or 1
                dist = math.sqrt(d2)
                f = -160 * alpha / d2
                pad = (a_["r"] + 20 if a_["kind"] == "topic" else a_["r"] + 34) + (b["r"] + 20 if b["kind"] == "topic" else b["r"] + 34)
                push = (pad - dist) / dist * 0.5 if dist < pad else 0
                for n, s in ((a_, -1), (b, 1)):
                    if n.get("fixed"):
                        continue
                    n["vx"] += s * (-f * dx + push * dx) * 0.5
                    n["vy"] += s * (-f * dy + push * dy) * 0.5
        for n in discs:                                   # gentle pull to the middle
            n["vx"] -= n["x"] * 0.06 * alpha
            n["vy"] -= n["y"] * 0.06 * alpha
            n["vx"] *= 0.6
            n["vy"] *= 0.6
            n["x"] += n["vx"]
            n["y"] += n["vy"]
        alpha *= 0.985
    _untangle_labels(nodes)
    _choose_labels(nodes)
    return nodes, links


FS = 25          # label size in map units; the picture is shown about half size on the home page


def _box(n):
    """The space a node and its label take up: (left, top, right, bottom)."""
    size = FS * 1.15 if n["kind"] == "topic" else FS
    lines = _lines(n)
    half = max(n["r"], max(len(t) for t in lines) * size * 0.3) + 6
    return n["x"] - half, n["y"] - n["r"] - 4, n["x"] + half, n["y"] + n["r"] + size * (0.4 + 1.2 * len(lines))


def _lines(n):
    if n["kind"] == "topic" and len(n["label"]) > 22:
        words = n["label"].split(" ")
        k = math.ceil(len(words) / 2)
        return [" ".join(words[:k]), " ".join(words[k:])]
    return [n["label"]]


def _choose_labels(nodes):
    """Label topics, then disciplines from the largest down, leaving out a label that would overlap one
    already placed. In a picture this size a few small disciplines go unlabeled; the live map has them all."""
    placed = []
    for n in sorted(nodes, key=lambda n: (n["kind"] != "topic", -n["n"])):
        b = _box(n)
        n["show"] = n["kind"] == "topic" or not any(
            min(b[2], q[2]) - max(b[0], q[0]) > 0 and min(b[3], q[3]) - max(b[1], q[1]) > 0 for q in placed)
        if n["show"]:
            placed.append(b)


def _untangle_labels(nodes, rounds=300):
    """Move disciplines apart until no two labels overlap (topics stay put)."""
    for _ in range(rounds):
        moved = False
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                if a.get("fixed") and b.get("fixed"):
                    continue
                al, at, ar, ab = _box(a)
                bl, bt, br, bb = _box(b)
                ox, oy = min(ar, br) - max(al, bl), min(ab, bb) - max(at, bt)
                if ox <= 0 or oy <= 0:
                    continue
                moved = True
                movers = [n for n in (a, b) if not n.get("fixed")]
                if oy < ox:                             # cheaper to separate up and down
                    sign = 1 if b["y"] >= a["y"] else -1
                    step = (oy + 1) / len(movers)
                    for n in movers:
                        n["y"] += step * (sign if n is b else -sign)
                else:
                    sign = 1 if b["x"] >= a["x"] else -1
                    step = (ox + 1) / len(movers)
                    for n in movers:
                        n["x"] += step * (sign if n is b else -sign)
        if not moved:
            return


def svg(data: dict) -> str:
    nodes, links = layout(data)
    boxes = [_box(n) for n in nodes]
    x0, y0 = min(b[0] for b in boxes) - 20, min(b[1] for b in boxes) - 20
    x1, y1 = max(b[2] for b in boxes) + 20, max(b[3] for b in boxes) + 6
    fs = FS
    foot = fs * 2.6
    w, h = x1 - x0, y1 - y0 + foot
    total = len(data["items"])
    boards = len({it["s"] for it in data["items"]})
    when = data.get("generated", "")[:10]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" '
           f'width="{w:.0f}" height="{h:.0f}" role="img" aria-labelledby="t">',
           f'<title id="t">STEMEd+ Atlas: {total:,} listings from {boards} STEMEd+ sources, by discipline and topic</title>',
           f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{w:.0f}" height="{h:.0f}" fill="#f2f7f2"/>',
           '<g stroke="#5f7a5f" stroke-opacity="0.28" stroke-linecap="round">']
    for l in links:
        out.append(f'<line x1="{l["d"]["x"]:.1f}" y1="{l["d"]["y"]:.1f}" x2="{l["p"]["x"]:.1f}" y2="{l["p"]["y"]:.1f}" '
                   f'stroke-width="{1 + 9 * l["w"]:.1f}"/>')
    out.append(f'</g><g font-family="{FONT}" fill="{INK}" text-anchor="middle">')
    for n in sorted(nodes, key=lambda n: n["kind"] == "topic"):
        x, y, r = n["x"], n["y"], n["r"]
        if n["kind"] == "topic":
            out.append(f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r:.1f}" height="{2 * r:.1f}" rx="8" '
                       f'fill="#f3d9cf" stroke="{RUST}" stroke-width="2.5"/>')
            lines, size, weight, color = _lines(n), fs * 1.15, 800, "#7a2814"
        else:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="#cfe3cf" stroke="{GREEN}" stroke-width="2"/>')
            lines, size, weight, color = [n["label"]], fs, 700, INK
        if not n.get("show", True):
            continue
        ty = y + r + size * 1.15
        tsp = "".join(f'<tspan x="{x:.1f}" dy="{0 if i == 0 else 1.15}em">{escape(t)}</tspan>' for i, t in enumerate(lines))
        out.append(f'<text y="{ty:.1f}" font-size="{size:.1f}" font-weight="{weight}" fill="{color}" '
                   f'stroke="#f2f7f2" stroke-width="{size / 4:.1f}" paint-order="stroke">{tsp}</text>')
    fy = y1 + foot * 0.55
    out.append(f'<text x="{x0 + w / 2:.0f}" y="{fy:.0f}" font-size="{fs * 1.05:.1f}" font-weight="700" fill="{GREEN}">'
               f'{total:,} listings · {boards} sources · updated {escape(when)}</text>')
    out.append("</g></svg>")
    return "\n".join(out) + "\n"
