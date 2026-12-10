#!/usr/bin/env python3
"""Draw the profile in udayan.co's own look and write README.md.

GitHub doesn't let a README carry its own styles, so each row of udayan.co's homepage (benji.org's construction: one
14px font, ink and one grey, grey labels in a 96px left column, "Name, what it is" rows) is drawn as a small picture
and wrapped in its own link. Every row comes in four versions: laptop and phone, light and dark; GitHub shows the
one that fits the visitor. Rows arrive in the homepage's quick stagger.

Content is read live every morning: projects and their lines (GitHub + udayan.co), writing (udayan.co), and the
contribution count and squares across all three accounts.

    python3 scripts/profile_rows.py [branch]      (branch whose files the README links to; default main)
"""

import datetime as dt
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
RAW = f"https://github.com/{USER}/{USER}/raw/{BRANCH}/rows/"
FONT = json.load(open(os.path.join(HERE, "font14.json"), encoding="utf-8"))
FAMILY = "ui-sans-serif,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
TRACK = -0.09

# udayan.co's homepage, measured 10 Dec 2026 (src/pages/index.astro + the live page)
LH, BASE, PAD = 20, FONT["baseline"], 5      # 20px lines, baseline 15px down, rows padded 5px top and bottom
GAP_SECTION = 46                              # after each section
DESK = {"w": 580, "label": 96}                # 580px column, 96px label column
PHONE = {"w": 320}                            # phones: label above its list, each line under its name
THEMES = {
    "light": {"ink": "#111111", "grey": "#000000", "grey_op": ".42", "rule": "#000000", "rule_op": ".08",
              "levels": activity.THEMES["light"]["levels"], "cell_line": activity.THEMES["light"]["cell_line"]},
    "dark": {"ink": "#ecebe6", "grey": "#a09e96", "grey_op": "1", "rule": "#ffffff", "rule_op": ".1",
             "levels": activity.THEMES["dark"]["levels"], "cell_line": activity.THEMES["dark"]["cell_line"]},
}


def width(text):
    return sum(FONT["widths"].get(ch, 7.6) + TRACK for ch in text)


def esc(text):
    return html.escape(text, quote=True)


def wrap(segments, first_width, width_after):
    """Greedy word wrap across coloured segments, like a browser: [[(text, kind), ...] per line]."""
    lines, line, used, limit = [], [], 0.0, first_width
    for text, kind in segments:
        for i, word in enumerate(re.split(r"(?<= )", text)):
            if not word:
                continue
            w = width(word.rstrip())
            if line and used + w > limit + 1:  # browsers fit up to ~1px more (sub-pixel widths)
                lines.append(line)
                line, used, limit = [], 0.0, width_after
                word = word.lstrip()
            line.append((word, kind))
            used += width(word)
    if line:
        lines.append(line)
    return lines


class Row:
    """One clickable row: a link, alt text, and a drawing per layout (laptop/phone) as (height, items)."""

    def __init__(self, href, alt):
        self.href, self.alt, self.draw = href, alt, {}


def text_line(x, y, parts, t, anchor=None):
    spans = "".join(
        f'<tspan fill="{t["ink"]}">{esc(s)}</tspan>' if k == "ink"
        else f'<tspan fill="{t["grey"]}" fill-opacity="{t["grey_op"]}">{esc(s)}</tspan>' for s, k in parts)
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:g}" y="{y:g}"{a} xml:space="preserve">{spans}</text>'


def svg(w, h, body, t, index):
    # the homepage's 45ms stagger for the rows a visitor sees first; rows further down fade in as soon as they're shown
    delay = index * 45 if index < 10 else 0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f"<style>text{{font-family:{FAMILY};font-size:14px;font-weight:450;letter-spacing:{TRACK}px}}"
            "@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
            f".in{{animation:rise .55s cubic-bezier(.2,.7,.2,1) both;animation-delay:{delay}ms}}"
            "@media (prefers-reduced-motion:reduce){.in{animation:none}}</style>"
            f'<g class="in">{body(t)}</g></svg>')


# ---------- content ----------
config = json.load(open(os.path.join(ROOT, "profile.json"), encoding="utf-8"))
projects = rr.projects(config)

page = rr.get("https://udayan.co/writing/")
writing = []
for href, item in re.findall(r'<li><a href="(/writing/[^"]+/)"[^>]*>(.*?)</a></li>', page, re.S):
    item = re.sub(r'<span class="tip"[^>]*>.*?</span>', "", item, flags=re.S)  # the "read if" line, if there is one
    title = re.search(r'<span class="writing-title"[^>]*>(.*?)<span class="writing-chapter">', item, re.S)
    chapter = re.search(r'<span class="writing-chapter">([^<]*)</span>', item)
    if not title or not chapter:
        rr.stop(f"udayan.co/writing/ changed its markup at {href}; nothing changed")
    date = dt.datetime.strptime(rr.plain(chapter.group(1)).partition(" · ")[2], "%d %b %Y")
    writing.append(("https://udayan.co" + href, rr.plain(title.group(1)), date.strftime("%b %Y")))
if not writing:
    rr.stop("udayan.co/writing/ listed no articles; nothing changed")
writing = writing[:5]

page = rr.get("https://udayan.co/100-days-of-careers/")
essays = len(re.findall(r'<li><a href="/100-days-of-careers/[^"]+/"', page))
if not essays:
    rr.stop("udayan.co/100-days-of-careers/ listed no essays; nothing changed")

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


def section(label, items, gap=True):
    """items: list of (href, alt, laptop_parts, phone_name_parts, phone_note_parts, value). Adds the section's rows."""
    for i, (href, alt, desk_parts, ph_name, ph_note, value) in enumerate(items):
        first, last = i == 0, gap and i == len(items) - 1
        row = Row(href, alt)
        # laptop: label in the left column on the first row; the line wraps inline under the name
        cw = DESK["w"] - DESK["label"]
        name_w = cw - 24 - (width(value) if value else 0)
        lines = wrap(desk_parts, name_w, name_w)
        h = PAD * 2 + LH * len(lines) + (GAP_SECTION if last else 0)

        def body_desk(t, lines=lines, value=value, first=first):
            out = [text_line(0, PAD + BASE, [(label, "grey")], t)] if first else []
            out += [text_line(DESK["label"], PAD + BASE + LH * n, ln, t) for n, ln in enumerate(lines)]
            if value:
                out.append(text_line(DESK["w"], PAD + BASE, [(value, "grey")], t, "end"))
            return "".join(out)
        row.draw["desk"] = (DESK["w"], h, body_desk)
        # phone: label above the list; the note on its own line(s) under the name
        pw = PHONE["w"]
        top = (PAD + LH + 6) if first else 0
        nw = pw - 24 - (width(value) if value else 0)
        name_lines = wrap(ph_name, nw, nw)
        note_lines = wrap(ph_note, pw, pw) if ph_note else []
        ph = top + PAD * 2 + LH * (len(name_lines) + len(note_lines)) + (GAP_SECTION if last else 0)

        def body_phone(t, top=top, name_lines=name_lines, note_lines=note_lines, value=value, first=first):
            out = [text_line(0, PAD + BASE, [(label, "grey")], t)] if first else []
            y = top + PAD + BASE
            for ln in name_lines + note_lines:
                out.append(text_line(0, y, ln, t))
                y += LH
            if value:
                out.append(text_line(pw, top + PAD + BASE, [(value, "grey")], t, "end"))
            return "".join(out)
        row.draw["phone"] = (pw, ph, body_phone)
        rows.append(row)


# first row: his name as a CLI banner (FIGlet "ANSI Shadow" in Claude Code's orange), drawn once by
# scripts/build_banner.py and kept in banner/; then the role in grey, the homepage's 20px, hairline and 42px
banner = Row("https://udayan.co", "Udayan Walvekar")
banner.src = f"https://github.com/{USER}/{USER}/raw/{BRANCH}/banner/"
rows.append(banner)


def role():
    row = Row("https://growthx.club", "Co-founder & CEO, GrowthX")
    for key, w in (("desk", DESK["w"]), ("phone", PHONE["w"])):
        def body(t, w=w):
            return (text_line(0, 16 + BASE, [("Co-founder & CEO, GrowthX", "grey")], t)
                    + f'<rect x="0" y="{16 + LH + 20}" width="{w}" height="1" fill="{t["rule"]}" fill-opacity="{t["rule_op"]}"/>')
        row.draw[key] = (w, 16 + LH + 20 + 1 + 42, body)
    rows.append(row)


role()

statement = "I build products, and the distribution that gets them used."
note = "Currently deep in self-improving agents, inference, and community systems."
about = Row("https://udayan.co/about/", f"About: {statement} {note}")
for key, w, x in (("desk", DESK["w"], DESK["label"]), ("phone", PHONE["w"], 0)):
    cw = w - x
    s_lines, n_lines = wrap([(statement, "ink")], cw, cw), wrap([(note, "grey")], cw, cw)
    top = 0 if key == "desk" else PAD + LH + 6

    def body(t, x=x, s_lines=s_lines, n_lines=n_lines, top=top):
        out = [text_line(0, PAD + BASE, [("About", "grey")], t)]
        y = top + PAD + BASE
        for ln in s_lines:
            out.append(text_line(x, y, ln, t))
            y += LH
        y += PAD
        for ln in n_lines:
            out.append(text_line(x, y, ln, t))
            y += LH
        return "".join(out)
    h = top + PAD + LH * len(s_lines) + PAD + LH * len(n_lines) + GAP_SECTION
    about.draw[key] = (w, h, body)
rows.append(about)

section("Writing", [(url, f"{title}, {month}", [(title, "ink")], [(title, "ink")], None, month) for url, title, month in writing]
        + [("https://udayan.co/100-days-of-careers/", f"100 days of careers, {essays} essays",
            [("100 days of careers", "ink"), (f", {essays} essays", "grey")],
            [("100 days of careers", "ink")], [(f"{essays} essays", "grey")], None)])

section("Projects", [(f"https://github.com/{USER}/{repo}", f"{title}, {line}",
                      [(title, "ink"), (", " + lower_first(line), "grey")],
                      [(title, "ink")], [(line, "grey")], None) for repo, title, _, _, line, _ in projects])

total = sum(totals.values())
count = f"{total:,} contributions in the last year"
across = "across my personal and GrowthX accounts"
section("Activity", [(f"https://github.com/{USER}/{USER}", f"{count}, {across}",
                      [(count, "ink"), (", " + across, "grey")], [(count, "ink")], [(across[0].upper() + across[1:], "grey")], None)], gap=False)

# the squares, in GitHub's own colours, as the last row of Activity (fits the 484px text column; 318px on phones)
squares = Row(f"https://github.com/{USER}/{USER}", "Contribution squares for the last year")
dates = sorted(totals)
first = dt.date.fromisoformat(dates[0])
first -= dt.timedelta(days=(first.weekday() + 1) % 7)
nonzero = sorted(n for n in totals.values() if n)
cuts = [nonzero[int(len(nonzero) * q)] for q in (0.25, 0.5, 0.75)] if nonzero else [0, 0, 0]
cells = []
for date in dates:
    d = dt.date.fromisoformat(date)
    cells.append(((d - first).days // 7, (d.weekday() + 1) % 7, activity.level(totals[date], cuts)))
weeks = max(c[0] for c in cells) + 1
for key, w, x, size, step in (("desk", DESK["w"], DESK["label"], 7, 9), ("phone", PHONE["w"], 0, 5, 6)):
    if x + weeks * step - (step - size) > w:
        rr.stop(f"{weeks} weeks of squares don't fit the {key} row; nothing changed")

    def body(t, x=x, size=size, step=step):
        r = 1.5 if size >= 7 else 1
        return "".join(
            f'<rect x="{x + col * step + .5:g}" y="{PAD + 3 + row * step + .5:g}" width="{size - 1}" height="{size - 1}" '
            f'rx="{r}" fill="{t["levels"][lv]}" stroke="{t["cell_line"]}"/>' for col, row, lv in cells)
    squares.draw[key] = (w, PAD + 3 + 7 * step - (step - size) + PAD + GAP_SECTION, body)
rows.append(squares)

section("Elsewhere", [
    ("https://x.com/udayan_w", "X, @udayan_w", [("X", "ink"), (", @udayan_w", "grey")], [("X", "ink")], [("@udayan_w", "grey")], None),
    ("https://www.linkedin.com/in/udayanw", "LinkedIn, udayanw", [("LinkedIn", "ink"), (", udayanw", "grey")],
     [("LinkedIn", "ink")], [("udayanw", "grey")], None),
    ("https://udayan.co", "Website, udayan.co", [("Website", "ink"), (", udayan.co", "grey")],
     [("Website", "ink")], [("udayan.co", "grey")], None),
])

# ---------- write ----------
out_dir = os.path.join(ROOT, "rows")
os.makedirs(out_dir, exist_ok=True)
for f in os.listdir(out_dir):
    if f.endswith(".svg"):
        os.remove(os.path.join(out_dir, f))
parts = []
for i, row in enumerate(rows):
    for key, (w, h, body) in row.draw.items():
        for theme, t in THEMES.items():
            with open(os.path.join(out_dir, f"{i:02d}-{key}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg(w, h, body, t, i))
    base = getattr(row, "src", None) or f"{RAW}{i:02d}-"
    parts.append(
        f'<a href="{esc(row.href)}"><picture>'
        f'<source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="{base}phone-dark.svg">'
        f'<source media="(max-width: 600px)" srcset="{base}phone-light.svg">'
        f'<source media="(prefers-color-scheme: dark)" srcset="{base}desk-dark.svg">'
        f'<img alt="{esc(row.alt)}" src="{base}desk-light.svg" align="top"></picture></a>')
readme = ("<!-- Drawn by scripts/profile_rows.py every morning, in udayan.co's look. Edit the script, not this file. -->\n\n"
          + "<br>\n".join(parts) + "\n")
with open(os.path.join(ROOT, "README.md") + ".tmp", "w", encoding="utf-8") as f:
    f.write(readme)
os.replace(os.path.join(ROOT, "README.md") + ".tmp", os.path.join(ROOT, "README.md"))
print(f"{len(rows)} rows, {total:,} contributions, {len(projects)} projects, {len(writing)} articles, {essays} essays")
