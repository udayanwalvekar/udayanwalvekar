#!/usr/bin/env python3
"""Write the profile README as real text, so every word on the profile can be selected and copied.

His words, 21 Dec 2026: "Update my GitHub to be ... text, like I should be able to copy paste it. Also, the project
should look as cool like Peter section. I don't like the current structure of mine." So (replacing the drawn rows of
10 Dec 2026, scripts/profile_rows.py in git history):

- Every word is markdown text in GitHub's own type. Only two pictures stay: his name as the orange CLI banner (his
  pick, 10 Dec 2026) and the year's contribution squares in GitHub's colours (a graph can't be text).
- Projects copy steipete's (Peter's) projects section: grouped under ### headings, one emoji each, the name in bold as
  the link, " - " and the project's line, star counts once a project has stars_from of them (profile.json).
- Order as he set it on 10 Dec 2026: name, role and intro, Activity, Projects, Writing, 100 days of careers (every
  essay), Elsewhere.

Content is read live on every run: projects and their lines (GitHub + udayan.co), articles and the careers essays
(udayan.co), and the contribution count and squares across all three accounts. If a source gives nothing, the run
stops before writing, so a site change never publishes an empty list.

    python3 scripts/build_readme.py [branch]      (branch whose files the README links to; default main)
"""

import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import activity  # noqa: E402
import refresh_readme as rr  # noqa: E402

USER = "udayanwalvekar"
SITE = "https://udayan.co"
BRANCH = sys.argv[1] if len(sys.argv) > 1 else "main"
# GitHub's file servers keep copies for 5 minutes, so a picture's file name carries a tag from its content: a changed
# picture gets a new address and shows at once (a ?v= tag doesn't survive GitHub's /raw/ redirect).
RAW = f"https://github.com/{USER}/{USER}/raw/{BRANCH}/"
PHONE_UPTO = 1279  # px of screen; the banner has a two-line phone version below this
SQUARES_W = 820  # the squares fill GitHub's README column on a laptop (829-846px); GitHub scales them down on a phone

config = json.load(open(os.path.join(ROOT, "profile.json"), encoding="utf-8"))


def esc(text):
    return html.escape(text, quote=True)


def link(text, href, bold=False):
    """A markdown link with a tooltip saying where it goes (his "fix it", 10 Dec 2026, to the one hover GitHub keeps)."""
    label = f"**{rr.md(text)}**" if bold else rr.md(text)
    return f'[{label}]({href} "{tip(href, text)}")'


def tip(href, name):
    url = urllib.parse.urlparse(href)
    host = url.hostname.removeprefix("www.") if url.hostname else href
    path = url.path.strip("/")
    if host == "github.com":
        words = f"Open {name} on GitHub"
    elif host == "udayan.co" and not path:
        words = "Open udayan.co"
    elif host == "udayan.co" and path.startswith(("writing/", "100-days-of-careers/")):
        words = "Read on udayan.co"
    elif host == "udayan.co":
        words = f"Open {name} on udayan.co"
    else:
        words = {"x.com": "Open on X", "linkedin.com": "Open on LinkedIn", "instagram.com": "Open on Instagram"}.get(host, f"Open {host}")
    return words.replace('"', "'")  # it sits inside the link's quotes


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
        out.append((SITE + href, rr.plain(title.group(1))))
    if not out:
        rr.stop(f"{url} listed nothing; nothing changed")
    return out


def picture(alt, files):
    """A themed picture: files = {"desk-dark": path, "desk-light": path, optional "phone-dark"/"phone-light"}."""
    phone = f"(max-width: {PHONE_UPTO}px)"
    sources = ""
    if "phone-dark" in files:
        sources += (f'<source media="(prefers-color-scheme: dark) and {phone}" srcset="{RAW}{files["phone-dark"]}">'
                    f'<source media="{phone}" srcset="{RAW}{files["phone-light"]}">')
    sources += f'<source media="(prefers-color-scheme: dark)" srcset="{RAW}{files["desk-dark"]}">'
    return f'<picture>{sources}<img alt="{esc(alt)}" src="{RAW}{files["desk-light"]}"></picture>'


# ---------- content (every read happens before anything is written) ----------
# Role and intro: his words on udayan.co's homepage. Typed here, so the run stops if the homepage stops saying them
# (he has sold GrowthX: when the site's role or intro changes, this line must change with it, not go on saying it).
ROLE, STATEMENT = "Co-founder & CEO", "I build products, and the distribution that gets them used."
NOTE = "Currently deep in self-improving agents, inference, and community systems."
home = rr.plain(rr.get(SITE + "/"))
for words in (ROLE + " of GrowthX", STATEMENT, NOTE):
    if words not in home:
        rr.stop(f"udayan.co's homepage no longer says \"{words}\"; update the intro in build_readme.py. Nothing changed")
projects = rr.projects(config)
writing = listed(SITE + "/writing/", "/writing/")[:5]
essays = listed(SITE + "/100-days-of-careers/", "/100-days-of-careers/")
totals = {}
for login in activity.ACCOUNTS:
    for date, n in activity.calendar(login).items():
        totals[date] = totals.get(date, 0) + n
total = sum(totals.values())


# ---------- the squares: the year's contributions in GitHub's colours, no labels (as since 10 Dec 2026) ----------
def squares_svg(theme):
    t = activity.THEMES[theme]
    dates = sorted(totals)
    start = dt.date.fromisoformat(dates[0])
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # columns start on Sunday, as on GitHub
    nonzero = sorted(n for n in totals.values() if n)
    cuts = [nonzero[int(len(nonzero) * q)] for q in (0.25, 0.5, 0.75)] if nonzero else [0, 0, 0]
    cells = [((dt.date.fromisoformat(d) - start).days // 7, (dt.date.fromisoformat(d).weekday() + 1) % 7,
              activity.level(totals[d], cuts)) for d in dates]
    weeks = max(c[0] for c in cells) + 1
    step = SQUARES_W / weeks
    size = round(step * 0.82, 2)
    h = round(6 * step + size + 1, 2)
    rects = "".join(
        f'<rect x="{col * step + .5:.2f}" y="{row * step + .5:.2f}" width="{size - 1:.2f}" height="{size - 1:.2f}" '
        f'rx="2" fill="{t["levels"][lv]}" stroke="{t["cell_line"]}"/>' for col, row, lv in cells)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SQUARES_W}" height="{h:g}" viewBox="0 0 {SQUARES_W} {h:g}">'
            f"{rects}</svg>")


out_dir = os.path.join(ROOT, "rows")
os.makedirs(out_dir, exist_ok=True)
for f in os.listdir(out_dir):
    if f.endswith(".svg"):
        os.remove(os.path.join(out_dir, f))
square_files = {}
for theme in activity.THEMES:
    content = squares_svg(theme)
    name = f"rows/squares-{theme}-{hashlib.sha1(content.encode()).hexdigest()[:8]}.svg"
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as f:
        f.write(content)
    square_files[f"desk-{theme}"] = name


# ---------- the README ----------
md = ["<!-- Written by scripts/build_readme.py every few hours. Edit the script, not this file. -->", ""]

# 1. His name as a CLI banner (FIGlet "ANSI Shadow" in Claude Code's orange), drawn once by scripts/build_banner.py
md += [picture("Udayan Walvekar", {f"{L}-{t}": f"banner/{L}-{t}.svg" for L in ("desk", "phone") for t in ("dark", "light")}), ""]

# 2. Role and intro (checked against the homepage above, with the other reads)
md += [f"**{ROLE}, GrowthX**", "", STATEMENT + "  ", NOTE, ""]

# 3. Activity first ("contributions can come on top", 10 Dec 2026)
md += ["## Activity", "",
       f"{total:,} contributions in the last year, across my personal and GrowthX accounts.", "",
       picture("Contribution squares for the last year", square_files), ""]

# 4. Projects, as steipete's: ### groups, emoji, **name** as the link, " - " and the line, stars once there are some
md += ["## Projects", ""]
for group in config["groups"]:
    members = [p for p in projects if p[3] == group]
    if not members:
        continue
    md += [f"### {group}", ""]
    for repo, title, emoji, _, line, stars in members:
        site = (config["projects"].get(repo) or {}).get("site_href")
        href = SITE + site if site else f"https://github.com/{USER}/{repo}"
        count = f" ({stars:,} stars)" if stars >= config["stars_from"] else ""
        md.append(f"- {emoji} {link(title, href, bold=True)}{count} - {rr.md(line)}")
    md.append("")

# 5. Writing: the newest articles (no dates)
md += ["## Writing", ""] + [f"- {link(title, url)}" for url, title in writing] + [""]

# 6. 100 days of careers: just its name ("Don't mention the title. Just do 100 days of careers."), every essay
md += ["## 100 days of careers", ""] + [f"- {link(title, url)}" for url, title in essays] + [""]

# 7. Elsewhere
md += ["## Elsewhere", "",
       f"- X: {link('@udayan_w', 'https://x.com/udayan_w')}",
       f"- LinkedIn: {link('udayanw', 'https://www.linkedin.com/in/udayanw')}",
       f"- Instagram: {link('udayanwalvekar', 'https://www.instagram.com/udayanwalvekar/')}",
       f"- Website: {link('udayan.co', 'https://udayan.co')}"]

path = os.path.join(ROOT, "README.md")
with open(path + ".tmp", "w", encoding="utf-8") as f:
    f.write("\n".join(md) + "\n")
os.replace(path + ".tmp", path)
print(f"{total:,} contributions, {len(projects)} projects, {len(writing)} articles, {len(essays)} essays")
