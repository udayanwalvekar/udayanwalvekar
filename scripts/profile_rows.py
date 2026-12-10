#!/usr/bin/env python3
"""Draw the profile in udayan.co's own look, filling GitHub's README column, and write README.md.

GitHub doesn't let a README carry its own styles, so each row (benji.org's construction, as on udayan.co: one font,
ink and one grey, grey labels in a left column, "Name, what it is" rows) is drawn as a picture and wrapped in its
own link. Every row comes in four versions: laptop and phone, light and dark; GitHub shows the one that fits.

Sizes (his words, 10 Dec 2026: "The width should be full ... everything bigger"): laptop rows fill the 846px
README column on any screen 1280px or wider (820 leaves room for a scrollbar), in 20px type; smaller screens get the 320px
phone rows in 16px type, so nothing shrinks to unreadable and the essay pairs never break apart. Order: name banner, intro, Projects, Writing, 100 days of
careers (every essay, inside Writing), Activity, Elsewhere.

Content is read live every morning: projects and their lines (GitHub + udayan.co), articles and the careers essays
(udayan.co), and the contribution count and squares across all three accounts.

    python3 scripts/profile_rows.py [branch]      (branch whose files the README links to; default main)
"""

import datetime as dt
import hashlib
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import activity  # noqa: E402
import refresh_readme as rr  # noqa: E402

USER = "udayanwalvekar"
BRANCH = sys.argv[1] if len(sys.argv) > 1 else "main"
# GitHub's file servers keep copies for 5 minutes (and different servers disagree for a while), so each row file's
# name carries a tag from its content: a changed picture gets a new address and shows at once. (A ?v= tag doesn't
# survive GitHub's /raw/ redirect, and direct raw.githubusercontent.com images get pulled out of their <picture>.)
RAW = f"https://github.com/{USER}/{USER}/raw/{BRANCH}/"
FONT = json.load(open(os.path.join(HERE, "font14.json"), encoding="utf-8"))  # measured at 14px; scaled per size
FAMILY = "ui-sans-serif,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
PHONE_UPTO = 1279  # px of screen; from 1280 up GitHub's README column is 829-846px (a 16px scrollbar takes some), so 820 fits

# udayan.co's homepage proportions (580px column, 96px labels, 14/20 type, 5px row padding, 46px between sections),
# scaled to fill GitHub's column on a laptop, and a phone version with the label above its list.
DESK = {"key": "desk", "w": 820, "label": 140, "size": 20, "lh": 28, "base": 21, "pad": 7, "gap": 64}
PHONE = {"key": "phone", "w": 320, "label": 0, "size": 16, "lh": 22, "base": 17, "pad": 6, "gap": 46}
LAYOUTS = (DESK, PHONE)
THEMES = {
    "light": {"ink": "#111111", "grey": "#000000", "grey_op": ".42", "rule": "#000000", "rule_op": ".08",
              "levels": activity.THEMES["light"]["levels"], "cell_line": activity.THEMES["light"]["cell_line"]},
    "dark": {"ink": "#ecebe6", "grey": "#a09e96", "grey_op": "1", "rule": "#ffffff", "rule_op": ".1",
             "levels": activity.THEMES["dark"]["levels"], "cell_line": activity.THEMES["dark"]["cell_line"]},
}


def track(L):
    return -0.09 * L["size"] / 14


def width(text, L):
    k = L["size"] / 14
    return sum(FONT["widths"].get(ch, 7.6) * k + track(L) for ch in text)


def esc(text):
    return html.escape(text, quote=True)


def wrap(segments, limit, L):
    """Greedy word wrap across coloured segments, like a browser: [[(text, kind), ...] per line]."""
    lines, line, used = [], [], 0.0
    for text, kind in segments:
        for word in re.split(r"(?<= )", text):
            if not word:
                continue
            if line and used + width(word.rstrip(), L) > limit + 1:  # browsers fit up to ~1px more
                lines.append(line)
                line, used = [], 0.0
                word = word.lstrip()
            line.append((word, kind))
            used += width(word, L)
    if line:
        lines.append(line)
    return lines


class Row:
    """One clickable picture: a link, alt text, and a drawing per layout: (width, height, body(theme))."""

    def __init__(self, href, alt):
        self.href, self.alt, self.draw, self.src, self.inline = href, alt, {}, None, False


def text_line(x, y, parts, t, anchor=None):
    spans = "".join(
        f'<tspan fill="{t["ink"]}">{esc(s)}</tspan>' if k == "ink"
        else f'<tspan fill="{t["grey"]}" fill-opacity="{t["grey_op"]}">{esc(s)}</tspan>' for s, k in parts)
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:g}" y="{y:g}"{a} xml:space="preserve">{spans}</text>'


def rule(y, w, t):
    return f'<rect x="0" y="{y}" width="{w}" height="1" fill="{t["rule"]}" fill-opacity="{t["rule_op"]}"/>'


def svg(L, w, h, body, t, index):
    # the homepage's 45ms stagger for the rows a visitor sees first; rows further down fade in as soon as they're shown
    delay = index * 45 if index < 10 else 0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}">'
            f"<style>text{{font-family:{FAMILY};font-size:{L['size']}px;font-weight:450;letter-spacing:{track(L):.3f}px}}"
            "@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
            f".in{{animation:rise .55s cubic-bezier(.2,.7,.2,1) both;animation-delay:{delay}ms}}"
            "@media (prefers-reduced-motion:reduce){.in{animation:none}}</style>"
            f'<g class="in">{body(t)}</g></svg>')


# ---------- content ----------
config = json.load(open(os.path.join(ROOT, "profile.json"), encoding="utf-8"))
projects = rr.projects(config)


def listed(url, prefix):
    """(link, title) for each item of a udayan.co list, the "read if" line and arrow removed."""
    page = rr.get(url)
    out = []
    for href, item in re.findall(rf'<li><a href="({prefix}[^"]+/)"[^>]*>(.*?)</a></li>', page, re.S):
        item = re.sub(r'<span class="tip"[^>]*>.*?</span>', "", item, flags=re.S)
        title = re.search(r'<span class="writing-title"[^>]*>(.*?)</span>(?:</span>)*\s*(?:<span class="writing-(?:chapter|arrow)"|$)',
                          item, re.S)
        if not title or not rr.plain(title.group(1)):
            rr.stop(f"{url} changed its markup at {href}; nothing changed")
        out.append(("https://udayan.co" + href, rr.plain(title.group(1))))
    if not out:
        rr.stop(f"{url} listed nothing; nothing changed")
    return out


writing = listed("https://udayan.co/writing/", "/writing/")[:5]
essays = listed("https://udayan.co/100-days-of-careers/", "/100-days-of-careers/")

totals = {}
for login in activity.ACCOUNTS:
    for date, n in activity.calendar(login).items():
        totals[date] = totals.get(date, 0) + n


def lower_first(line):
    """The line as udayan.co's homepage prints it after "Name, " (its own casing); a guess only if it isn't known."""
    if line in rr.SITE_CASING:
        return rr.SITE_CASING[line]
    return line[0].lower() + line[1:] if len(line) > 1 and not line[1].isupper() else line


# ---------- rows ----------
rows = []


def label_lines(label, L):
    return wrap([(label, "grey")], L["label"] - 16, L) if L["label"] else [[(label, "grey")]]


def section(label, items, gap=True, above=0):
    """items: (href, alt, laptop_parts, phone_name_parts, phone_note_parts). One row each, label on the first.
    above: extra space above the first item (for a row that continues a section, label None)."""
    for i, (href, alt, desk_parts, ph_name, ph_note) in enumerate(items):
        first, last = i == 0 and label is not None, gap and i == len(items) - 1
        lift = above if i == 0 else 0
        row = Row(href, alt)
        for L in LAYOUTS:
            if L is DESK:  # label in the left column; "Name, what it is" wraps under the name
                lab = label_lines(label, L) if first else []
                lines = wrap(desk_parts, L["w"] - L["label"] - 24, L)
                n = max(len(lines), len(lab))
                h = lift + L["pad"] * 2 + L["lh"] * n + (L["gap"] if last else 0)

                def body(t, L=L, lab=lab, lines=lines, lift=lift):
                    y0 = lift + L["pad"] + L["base"]
                    out = [text_line(0, y0 + L["lh"] * k, ln, t) for k, ln in enumerate(lab)]
                    out += [text_line(L["label"], y0 + L["lh"] * k, ln, t) for k, ln in enumerate(lines)]
                    return "".join(out)
            else:  # phone: label above the list; the note on its own line(s) under the name
                top = (L["pad"] + L["lh"] + 6) if first else lift
                lines = wrap(ph_name, L["w"] - 8, L) + (wrap(ph_note, L["w"], L) if ph_note else [])
                h = top + L["pad"] * 2 + L["lh"] * len(lines) + (L["gap"] if last else 0)

                def body(t, L=L, top=top, lines=lines, first=first):
                    out = [text_line(0, L["pad"] + L["base"], [(label, "grey")], t)] if first else []
                    out += [text_line(0, top + L["pad"] + L["base"] + L["lh"] * k, ln, t) for k, ln in enumerate(lines)]
                    return "".join(out)
            row.draw[L["key"]] = (L["w"], h, body)
        rows.append(row)


# 1. His name as a CLI banner (FIGlet "ANSI Shadow" in Claude Code's orange), drawn once by scripts/build_banner.py
banner = Row("https://udayan.co", "Udayan Walvekar")
banner.src = "banner/"
rows.append(banner)

# 2. The role, then the statement and its note, then udayan.co's hairline (the old About section, now the intro)
role = Row("https://growthx.club", "Co-founder & CEO, GrowthX")
for L in LAYOUTS:
    def body(t, L=L):
        return text_line(0, 18 + L["base"], [("Co-founder & CEO, GrowthX", "grey")], t)
    role.draw[L["key"]] = (L["w"], 18 + L["lh"], body)
rows.append(role)

statement = "I build products, and the distribution that gets them used."
note = "Currently deep in self-improving agents, inference, and community systems."
intro = Row("https://udayan.co/about/", f"{statement} {note}")
for L in LAYOUTS:
    s_lines, n_lines = wrap([(statement, "ink")], L["w"], L), wrap([(note, "grey")], L["w"], L)
    rule_y = L["pad"] + L["lh"] * (len(s_lines) + len(n_lines)) + 28

    def body(t, L=L, s_lines=s_lines, n_lines=n_lines, rule_y=rule_y):
        out = [text_line(0, L["pad"] + L["base"] + L["lh"] * k, ln, t) for k, ln in enumerate(s_lines + n_lines)]
        return "".join(out) + rule(rule_y, L["w"], t)
    intro.draw[L["key"]] = (L["w"], rule_y + 1 + L["gap"] - 4, body)
rows.append(intro)

# 3. Projects (GitHub order: most recently worked on first)
section("Projects", [(f"https://github.com/{USER}/{repo}", f"{title}, {line}",
                      [(title, "ink"), (", " + lower_first(line), "grey")],
                      [(title, "ink")], [(line, "grey")]) for repo, title, _, _, line, _ in projects])

# 4. Writing: the newest articles (no dates), then 100 days of careers with every essay, as udayan.co keeps the series
#    inside Writing. Essays: two columns on a laptop (pairs side by side, in order), one per row on a phone, in grey.
section("Writing", [(url, title, [(title, "ink")], [(title, "ink")], None) for url, title in writing], gap=False)
SERIES, SERIES_LINE = "100 days of careers", "a series about finding clarity and building a career on purpose"
section(None, [("https://udayan.co/100-days-of-careers/", f"{SERIES}, {SERIES_LINE}",
                [(SERIES, "ink"), (", " + SERIES_LINE, "grey")], [(SERIES, "ink")], [(SERIES_LINE[0].upper() + SERIES_LINE[1:], "grey")])],
        gap=False, above=14)
cw = (DESK["w"] - DESK["label"]) / 2
pairs = [essays[i:i + 2] for i in range(0, len(essays), 2)]
for p, pair in enumerate(pairs):
    last = p == len(pairs) - 1
    wrapped = [wrap([(title, "grey")], cw - 24, DESK) for _, title in pair]
    h = DESK["pad"] * 2 + DESK["lh"] * max(len(w) for w in wrapped) + (DESK["gap"] if last else 0)
    for c, ((url, title), lines) in enumerate(zip(pair, wrapped)):
        row = Row(url, title)
        row.inline = c == 0 and len(pair) == 2  # the next essay sits beside it on a laptop (and below it on a phone)
        x0, w = (DESK["label"], DESK["label"] + cw) if c == 0 else (0, cw)

        def body(t, x0=x0, lines=lines):
            return "".join(text_line(x0, DESK["pad"] + DESK["base"] + DESK["lh"] * k, ln, t) for k, ln in enumerate(lines))
        row.draw["desk"] = (w, h, body)
        index = 2 * p + c
        plines = wrap([(title, "grey")], PHONE["w"] - 8, PHONE)
        ph = PHONE["pad"] * 2 + PHONE["lh"] * len(plines) + (PHONE["gap"] if index == len(essays) - 1 else 0)

        def pbody(t, plines=plines):
            return "".join(text_line(0, PHONE["pad"] + PHONE["base"] + PHONE["lh"] * k, ln, t) for k, ln in enumerate(plines))
        row.draw["phone"] = (PHONE["w"], ph, pbody)
        rows.append(row)

# 6. Activity: the count, then the year's squares in GitHub's own colours, as wide as the text column
total = sum(totals.values())
count = f"{total:,} contributions in the last year"
across = "across my personal and GrowthX accounts"
section("Activity", [(f"https://github.com/{USER}/{USER}", f"{count}, {across}",
                      [(count, "ink"), (", " + across, "grey")], [(count, "ink")], [(across[0].upper() + across[1:], "grey")])],
        gap=False)
squares = Row(f"https://github.com/{USER}/{USER}", "Contribution squares for the last year")
dates = sorted(totals)
start = dt.date.fromisoformat(dates[0])
start -= dt.timedelta(days=(start.weekday() + 1) % 7)
nonzero = sorted(n for n in totals.values() if n)
cuts = [nonzero[int(len(nonzero) * q)] for q in (0.25, 0.5, 0.75)] if nonzero else [0, 0, 0]
cells = [((dt.date.fromisoformat(d) - start).days // 7, (dt.date.fromisoformat(d).weekday() + 1) % 7,
          activity.level(totals[d], cuts)) for d in dates]
weeks = max(c[0] for c in cells) + 1
for L in LAYOUTS:
    x = L["label"]
    span = L["w"] - x
    step = span / weeks if L is DESK else min(6, span / weeks)
    size = round(step * 0.82, 2)
    if x + (weeks - 1) * step + size > L["w"] + 0.01:
        rr.stop(f"{weeks} weeks of squares don't fit the {L['key']} row; nothing changed")

    def body(t, x=x, size=size, step=step, L=L):
        r = 2 if size >= 9 else 1
        return "".join(
            f'<rect x="{x + col * step + .5:.2f}" y="{L["pad"] + 4 + row * step + .5:.2f}" width="{size - 1:.2f}" '
            f'height="{size - 1:.2f}" rx="{r}" fill="{t["levels"][lv]}" stroke="{t["cell_line"]}"/>' for col, row, lv in cells)
    squares.draw[L["key"]] = (L["w"], round(L["pad"] + 4 + 6 * step + size + L["pad"] + L["gap"], 2), body)
rows.append(squares)

# 7. Elsewhere (unchanged, his "Elsewhere is fine")
section("Elsewhere", [
    ("https://x.com/udayan_w", "X, @udayan_w", [("X", "ink"), (", @udayan_w", "grey")], [("X", "ink")], [("@udayan_w", "grey")]),
    ("https://www.linkedin.com/in/udayanw", "LinkedIn, udayanw", [("LinkedIn", "ink"), (", udayanw", "grey")],
     [("LinkedIn", "ink")], [("udayanw", "grey")]),
    ("https://udayan.co", "Website, udayan.co", [("Website", "ink"), (", udayan.co", "grey")],
     [("Website", "ink")], [("udayan.co", "grey")]),
], gap=False)

# ---------- write ----------
out_dir = os.path.join(ROOT, "rows")
os.makedirs(out_dir, exist_ok=True)
for f in os.listdir(out_dir):
    if f.endswith(".svg"):
        os.remove(os.path.join(out_dir, f))
html_rows = []
for i, row in enumerate(rows):
    names = {}
    for L in LAYOUTS:
        if L["key"] not in row.draw:
            continue
        w, h, body = row.draw[L["key"]]
        for theme, t in THEMES.items():
            content = svg(L, w, h, body, t, i)
            name = f"{i:02d}-{L['key']}-{theme}-{hashlib.sha1(content.encode()).hexdigest()[:8]}.svg"
            with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
                f.write(content)
            names[f"{L['key']}-{theme}.svg"] = "rows/" + name

    def url(name, row=row, names=names):
        return RAW + (row.src + name if row.src else names[name])
    phone = f"(max-width: {PHONE_UPTO}px)"
    html_rows.append(
        f'<a href="{esc(row.href)}"><picture>'
        f'<source media="(prefers-color-scheme: dark) and {phone}" srcset="{url("phone-dark.svg")}">'
        f'<source media="{phone}" srcset="{url("phone-light.svg")}">'
        f'<source media="(prefers-color-scheme: dark)" srcset="{url("desk-dark.svg")}">'
        f'<img alt="{esc(row.alt)}" src="{url("desk-light.svg")}" align="top"></picture></a>'
        + ("" if row.inline else "<br>\n"))
body_html = "".join(html_rows)
if body_html.endswith("<br>\n"):
    body_html = body_html[: -len("<br>\n")]
readme = ("<!-- Drawn by scripts/profile_rows.py every morning, in udayan.co's look. Edit the script, not this file. -->\n\n"
          + body_html + "\n")
with open(os.path.join(ROOT, "README.md") + ".tmp", "w", encoding="utf-8") as f:
    f.write(readme)
os.replace(os.path.join(ROOT, "README.md") + ".tmp", os.path.join(ROOT, "README.md"))
print(f"{len(rows)} rows, {total:,} contributions, {len(projects)} projects, {len(writing)} articles, {len(essays)} essays")
