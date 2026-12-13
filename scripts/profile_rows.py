#!/usr/bin/env python3
"""Draw the profile in udayan.co's own look, filling GitHub's README column, and write README.md.

GitHub doesn't let a README carry its own styles, so each row (benji.org's construction, as on udayan.co: labels in a
left column; projects as a name with its line below, other lists one item per row) is drawn as a picture. Only list
items are links, each as wide as its words on a laptop. Every picture comes in four versions: laptop and phone, light
and dark; GitHub shows the one that fits.

His words, 10 Dec 2026 (evening): "Reduce the font size to be normal. Don't do black and white. Do all white
everywhere ... emojis, just like [steipete] for the project section ... all like DM mono font ... contributions can
come on top ... add my Instagram". So: every word in DM Mono (embedded in each picture, only the letters it uses) at
ordinary reading size, except the intro, in Instrument Serif (his pick, 10 Dec 2026); all in one colour (white on
dark, ink on light); the orange name banner and the green squares are the only colour. One emoji before each
project. Laptop rows fill the README column on screens 1280px or wider (820 leaves room for a scrollbar); smaller
screens get 320px phone rows.
Order: name banner, intro, Activity, Projects, Writing, 100 days of careers (every essay), Elsewhere.

Content is read live every three hours: projects and their lines (GitHub + udayan.co), articles and the careers essays
(udayan.co), and the contribution count and squares across all three accounts.

    pip install fonttools
    python3 scripts/profile_rows.py [branch]      (branch whose files the README links to; default main)
"""

import base64
import datetime as dt
import math
import hashlib
import html
import io
import json
import os
import re
import sys
import urllib.parse

from fontTools import subset
from fontTools.ttLib import TTFont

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
FONT_FILE = os.path.join(ROOT, "fonts", "DMMono-Regular.ttf")  # Google Fonts' DM Mono, SIL Open Font License
ADVANCE = 0.6  # DM Mono: every letter is 600/1000 of the type size wide, so line widths are exact
FAMILY = "'DM Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
# The intro (statement + note) only: Instrument Serif, his pick from six fonts on 10 Dec 2026 ("Intro font: Instrument
# Serif"), at 20px on a laptop and 19 on a phone, 1.6 line height, as the options page showed it. SIL Open Font License.
SERIF_FILE = os.path.join(ROOT, "fonts", "InstrumentSerif-Regular.ttf")
SERIF_FAMILY = "'Instrument Serif',Georgia,'Times New Roman',serif"
SERIF_SIZE = {"desk": 20, "phone": 19}
EMOJI = "'Apple Color Emoji','Segoe UI Emoji','Noto Color Emoji',sans-serif"
PHONE_UPTO = 1279  # px of screen; from 1280 up GitHub's README column is 829-846px (a 16px scrollbar takes some), so 820 fits

# Laptop: 15px type (about GitHub's own README size; DM Mono reads larger than a sans at the same px), a 200px label
# column (fits "100 days of careers"), udayan.co's proportions for padding and the space between sections.
# Phone: 14px, the label above its list. "icon": where a project's name starts after its emoji.
DESK = {"key": "desk", "w": 820, "label": 200, "size": 15, "lh": 24, "base": 17, "pad": 5, "gap": 48, "icon": 28}
PHONE = {"key": "phone", "w": 320, "label": 0, "size": 14, "lh": 22, "base": 16, "pad": 5, "gap": 40, "icon": 26}
LAYOUTS = (DESK, PHONE)
# One colour for every word: GitHub's own text colour beside it (the sidebar's), so the rows match the page.
THEMES = {
    "light": {"ink": activity.THEMES["light"]["fg"], "rule": "#000000", "rule_op": ".08",
              "levels": activity.THEMES["light"]["levels"], "cell_line": activity.THEMES["light"]["cell_line"]},
    "dark": {"ink": activity.THEMES["dark"]["fg"], "rule": "#ffffff", "rule_op": ".1",
             "levels": activity.THEMES["dark"]["levels"], "cell_line": activity.THEMES["dark"]["cell_line"]},
}


DM_LETTERS = set(TTFont(FONT_FILE).getBestCmap())


def width(text, L):
    # a letter DM Mono lacks (an emoji, ★, CJK) is drawn by a wider fallback font: count it as 1.3 of the type size
    return sum(ADVANCE if ord(ch) in DM_LETTERS else 1.3 for ch in text) * L["size"]


def _serif_metrics():
    font = TTFont(SERIF_FILE)
    upm = font["head"].unitsPerEm
    hmtx = font["hmtx"]
    adv = {chr(c): hmtx[g][0] / upm for c, g in font.getBestCmap().items()}
    return adv, font["hhea"].ascent / upm, -font["hhea"].descent / upm


SERIF_ADV, SERIF_ASC, SERIF_DESC = _serif_metrics()


def serif_layout(L):
    """Instrument Serif in this layout, for the intro: (line height, baseline in its line, width function)."""
    size = SERIF_SIZE[L["key"]]
    lh = round(size * 1.6)
    base = round((lh - (SERIF_ASC + SERIF_DESC) * size) / 2 + SERIF_ASC * size, 1)
    return lh, base, lambda text, _L=None: sum(SERIF_ADV.get(ch, 0.6) for ch in text) * size


def esc(text):
    return html.escape(text, quote=True)


def wrap(text, limit, L, measure=width):
    """Greedy word wrap, like a browser: [line, ...]."""
    lines, line = [], ""
    for word in re.split(r"(?<= )", text):
        if line and measure((line + word).rstrip(), L) > limit:
            lines.append(line.rstrip())
            line = word.lstrip()
        else:
            line += word
    if line:
        lines.append(line.rstrip())
    return lines


class Row:
    """One picture, a link or not: href, alt text, and a drawing per layout: (width, height, body(theme))."""

    def __init__(self, href, alt, br=True):
        # href None: not a link (GitHub leaves an unlinked picture unclickable). br False: the next picture sits beside
        # this one. shared: a fixed file for a layout instead of a drawing (the blank spacer of the label column).
        self.href, self.alt, self.br, self.draw, self.src, self.serif, self.shared = href, alt, br, {}, None, False, {}
        self.tip = None  # the link's hover tooltip (a title attribute: the one hover GitHub keeps)


def text_line(x, y, text, t):
    return f'<text x="{x:g}" y="{y:g}" fill="{t["ink"]}" xml:space="preserve">{esc(text)}</text>'


def emoji(x, y, char):
    return f'<text class="e" x="{x:g}" y="{y:g}">{esc(char)}</text>'


FACES = {}


def font_face(letters, file=FONT_FILE, family="DM Mono"):
    """@font-face carrying only these letters of the font (a picture on GitHub can't load a font from anywhere else)."""
    key = (file, "".join(sorted(set(letters))))
    if key not in FACES:
        font = TTFont(file, recalcTimestamp=False)  # same letters, same bytes: an unchanged row keeps its name
        options = subset.Options()
        options.hinting = False
        sub = subset.Subsetter(options)
        sub.populate(text=key[1])
        sub.subset(font)
        font.flavor = "woff"
        buf = io.BytesIO()
        font.save(buf)
        FACES[key] = (f"@font-face{{font-family:'{family}';font-weight:400;"
                      f"src:url(data:font/woff;base64,{base64.b64encode(buf.getvalue()).decode()}) format('woff')}}")
    return FACES[key]


def rule(y, w, t):
    return f'<rect x="0" y="{y}" width="{w}" height="1" fill="{t["rule"]}" fill-opacity="{t["rule_op"]}"/>'


def svg(L, w, h, body, t, index, serif=False):
    # the homepage's 45ms stagger for the rows a visitor sees first; rows further down fade in as soon as they're shown
    delay = index * 45 if index < 10 else 0
    drawn = body(t)
    letters = html.unescape("".join(re.findall(r'<text (?!class="e")[^>]*>([^<]*)</text>', drawn)))
    if serif:
        face = font_face(letters, SERIF_FILE, "Instrument Serif") if letters else ""
        family, size = SERIF_FAMILY, SERIF_SIZE[L["key"]]
    else:
        face = font_face(letters) if letters else ""
        family, size = FAMILY, L["size"]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}">'
            f"<style>{face}text{{font-family:{family};font-size:{size}px;font-weight:400}}"
            f".e{{font-family:{EMOJI}}}"
            "@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
            f".in{{animation:rise .55s cubic-bezier(.2,.7,.2,1) both;animation-delay:{delay}ms}}"
            "@media (prefers-reduced-motion:reduce){.in{animation:none}}</style>"
            f'<g class="in">{drawn}</g></svg>')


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
_cmap = DM_LETTERS
_missing = {ch for text in [t for _, t in writing + essays] + [f"{p[1]}, {p[4]}" for p in projects]
            for ch in text if ord(ch) not in _cmap and not ch.isspace()}
if _missing:
    print(f"::warning::DM Mono has no {''.join(sorted(_missing))}; those letters fall back to another font")

totals = {}
for login in activity.ACCOUNTS:
    for date, n in activity.calendar(login).items():
        totals[date] = totals.get(date, 0) + n


# ---------- rows ----------
rows = []
# label column on a laptop, nothing on a phone; the width is in the name, so a changed width gets a new address
SPACER = {"desk": f"rows/spacer-desk-{DESK['label']}.svg", "phone": "rows/spacer-phone-0.svg"}


def tip(href, name):
    """Where a link goes, shown as a tooltip on hover (his "fix it", 10 Dec 2026, to the one hover GitHub allows)."""
    url = urllib.parse.urlparse(href)
    host = url.hostname.removeprefix("www.") if url.hostname else href  # lower-case, no port
    if host == "github.com":
        return f"Open {name} on GitHub"
    if host == "udayan.co":
        return "Read on udayan.co" if url.path.strip("/") else "Open udayan.co"
    return {"x.com": "Open on X", "linkedin.com": "Open on LinkedIn", "instagram.com": "Open on Instagram"}.get(host, f"Open {host}")


def section(label, items, pad=None):
    """A list of links, each clickable only on its own words (his words, 10 Dec 2026: "why is the full page clickable?").

    items: (href, alt, text or [paragraph, ...], icon or None). Paragraphs stack; pad: space above and below each item
    if not the layout's own. Each item is two pictures side by side: the label column (the section's label on the first
    item, a blank spacer after it; not a link) and the item itself, as wide as its words on a laptop. A head row before
    them holds the space between sections, and on a phone the label above the list."""
    head = Row(None, label)
    for L in LAYOUTS:
        if L is DESK:
            head.draw["desk"] = (L["w"], L["gap"], lambda t: "")
        else:
            head.draw["phone"] = (L["w"], L["gap"] + L["pad"] + L["lh"] + 6,
                                  lambda t, L=L: text_line(0, L["gap"] + L["pad"] + L["base"], label, t))
    rows.append(head)
    for i, (href, alt, text, icon) in enumerate(items):
        first, end = i == 0, i == len(items) - 1
        side, item = Row(None, "", br=False), Row(href, alt)
        item.tip = tip(href, text if isinstance(text, str) else text[0])
        side.shared = {"phone": SPACER["phone"]} if first else dict(SPACER)
        for L in LAYOUTS:
            p = L["pad"] if pad is None else pad[L["key"]]
            above, below = (L["pad"] if first else p), (L["pad"] if end else p)  # the section's outer edges stay as elsewhere
            ix = L["icon"] if icon else 0
            lines = [ln for para in ([text] if isinstance(text, str) else text)
                     for ln in wrap(para, L["w"] - L["label"] - ix, L)]
            h = above + below + L["lh"] * len(lines)
            y0 = above + L["base"]
            if L is DESK and first:
                side.draw["desk"] = (L["label"], h, lambda t, y0=y0: text_line(0, y0, label, t))
            # a phone keeps the full row width, so every phone row scales alike and the whole row is one tap target
            # a little room past the last letter, so a fallback glyph or rounding never clips it
            w = min(math.ceil(ix + max(width(ln, L) for ln in lines)) + 4, L["w"] - L["label"]) if L is DESK else L["w"]

            def body(t, L=L, y0=y0, ix=ix, lines=lines, icon=icon):
                out = [emoji(0, y0, icon)] if icon else []
                out += [text_line(ix, y0 + L["lh"] * k, ln, t) for k, ln in enumerate(lines)]
                return "".join(out)
            item.draw[L["key"]] = (w, h, body)
        rows.extend([side, item])


# 1. His name as a CLI banner (FIGlet "ANSI Shadow" in Claude Code's orange), drawn once by scripts/build_banner.py
banner = Row(None, "Udayan Walvekar")
banner.src = "banner/"
rows.append(banner)

# 2. The role, then the statement and its note, then udayan.co's hairline. Not links. The role is in the intro's
#    Instrument Serif too (his words, 10 Dec 2026: "make title also instrument").
role = Row(None, "Co-founder & CEO, GrowthX")
role.serif = True
for L in LAYOUTS:
    lh, base, _ = serif_layout(L)

    def body(t, base=base):
        return text_line(0, 18 + base, "Co-founder & CEO, GrowthX", t)
    role.draw[L["key"]] = (L["w"], 18 + lh + 6, body)  # a little air between the role and the statement
rows.append(role)

statement = "I build products, and the distribution that gets them used."
note = "Currently deep in self-improving agents, inference, and community systems."
intro = Row(None, f"{statement} {note}")
intro.serif = True
for L in LAYOUTS:
    lh, base, measure = serif_layout(L)
    lines = wrap(statement, L["w"], L, measure) + wrap(note, L["w"], L, measure)
    rule_y = L["pad"] + lh * len(lines) + 24

    def body(t, L=L, lines=lines, rule_y=rule_y, lh=lh, base=base):
        out = [text_line(0, L["pad"] + base + lh * k, ln, t) for k, ln in enumerate(lines)]
        return "".join(out) + rule(rule_y, L["w"], t)
    intro.draw[L["key"]] = (L["w"], rule_y + 1 + L["gap"] - 8, body)
rows.append(intro)

# 3. Activity first ("contributions can come on top"): the count, then the year's squares in GitHub's own colours
total = sum(totals.values())
count = f"{total:,} contributions in the last year, across my personal and GrowthX accounts"
counted = Row(None, count)  # not a link: label and count in one full-width picture
for L in LAYOUTS:
    lines = wrap(count, L["w"] - L["label"], L)
    top = (L["pad"] + L["lh"] + 6) if L is PHONE else 0

    def body(t, L=L, lines=lines, top=top):
        y0 = top + L["pad"] + L["base"]
        out = [text_line(0, (L["pad"] + L["base"]) if L is PHONE else y0, "Activity", t)]
        return "".join(out + [text_line(L["label"], y0 + L["lh"] * k, ln, t) for k, ln in enumerate(lines)])
    counted.draw[L["key"]] = (L["w"], top + L["pad"] * 2 + L["lh"] * len(lines), body)
rows.append(counted)
squares = Row(None, "Contribution squares for the last year")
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
    squares.draw[L["key"]] = (L["w"], round(L["pad"] + 4 + 6 * step + size + L["pad"], 2), body)  # gap: next head
rows.append(squares)

# 4. Projects (GitHub order: most recently worked on first), each with its emoji, as steipete's profile does.
#    The name alone, its line below in sentence case, and more space between projects than elsewhere (his words,
#    10 Dec 2026: "CCD, no comma, and then one line below it ... increase in projects only, only in projects").
section("Projects", [(f"https://github.com/{USER}/{repo}", f"{title}. {line}", [title, line], icon)
                     for repo, title, icon, _, line, _ in projects], pad={"desk": 12, "phone": 11})

# 5. Writing: the newest articles (no dates)
section("Writing", [(url, title, title, None) for url, title in writing])

# 6. 100 days of careers: just its name ("Don't mention the title. Just do 100 days of careers."), every essay
section("100 days of careers", [(url, title, title, None) for url, title in essays])

# 7. Elsewhere
section("Elsewhere", [
    ("https://x.com/udayan_w", "X, @udayan_w", "X, @udayan_w", None),
    ("https://www.linkedin.com/in/udayanw", "LinkedIn, udayanw", "LinkedIn, udayanw", None),
    ("https://www.instagram.com/udayanwalvekar/", "Instagram, udayanwalvekar", "Instagram, udayanwalvekar", None),
    ("https://udayan.co", "Website, udayan.co", "Website, udayan.co", None),
])

# ---------- write ----------
out_dir = os.path.join(ROOT, "rows")
os.makedirs(out_dir, exist_ok=True)
for f in os.listdir(out_dir):
    if f.endswith(".svg"):
        os.remove(os.path.join(out_dir, f))
for key, w in (("desk", DESK["label"]), ("phone", 0)):  # blank, not a link: the label column beside a list item
    with open(os.path.join(ROOT, SPACER[key]), "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="1" viewBox="0 0 {w} 1"/>')
html_rows = []
for i, row in enumerate(rows):
    names = {}
    for L in LAYOUTS:
        if L["key"] not in row.draw:
            if L["key"] in row.shared:
                names.update({f"{L['key']}-{theme}.svg": row.shared[L["key"]] for theme in THEMES})
            continue
        w, h, body = row.draw[L["key"]]
        for theme, t in THEMES.items():
            content = svg(L, w, h, body, t, i, row.serif)
            name = f"{i:02d}-{L['key']}-{theme}-{hashlib.sha1(content.encode()).hexdigest()[:8]}.svg"
            with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
                f.write(content)
            names[f"{L['key']}-{theme}.svg"] = "rows/" + name

    def url(name, row=row, names=names):
        return RAW + (row.src + name if row.src else names[name])
    phone = f"(max-width: {PHONE_UPTO}px)"
    picture = (f'<picture>'
               f'<source media="(prefers-color-scheme: dark) and {phone}" srcset="{url("phone-dark.svg")}">'
               f'<source media="{phone}" srcset="{url("phone-light.svg")}">'
               f'<source media="(prefers-color-scheme: dark)" srcset="{url("desk-dark.svg")}">'
               f'<img alt="{esc(row.alt)}" src="{url("desk-light.svg")}" align="top"></picture>')
    title = f' title="{esc(row.tip)}"' if row.tip else ""
    html_rows.append((f'<a href="{esc(row.href)}"{title}>{picture}</a>' if row.href else picture) + ("<br>\n" if row.br else ""))
body_html = "".join(html_rows)
if body_html.endswith("<br>\n"):
    body_html = body_html[: -len("<br>\n")]
readme = ("<!-- Drawn by scripts/profile_rows.py every three hours, in udayan.co's look. Edit the script, not this file. -->\n\n"
          + body_html + "\n")
with open(os.path.join(ROOT, "README.md") + ".tmp", "w", encoding="utf-8") as f:
    f.write(readme)
os.replace(os.path.join(ROOT, "README.md") + ".tmp", os.path.join(ROOT, "README.md"))
print(f"{len(rows)} rows, {total:,} contributions, {len(projects)} projects, {len(writing)} articles, {len(essays)} essays")
