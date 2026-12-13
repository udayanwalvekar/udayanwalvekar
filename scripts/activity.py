#!/usr/bin/env python3
"""Draw one contribution graph that adds up several GitHub accounts, in GitHub's own look.

Since 10 Dec 2026 profile_rows.py uses calendar(), level() and THEMES from here for the Activity row; running this
file still draws the full-size graph, which the README no longer shows.

Reads each account's public contribution calendar (github.com/users/<name>/contributions, no token needed),
adds the counts day by day, and writes activity-light.svg and activity-dark.svg: the calendar as GitHub draws it on
a profile (plain squares, Mon/Wed/Fri, months, Less/More), so the README can show the one that matches the
viewer's GitHub theme.

    python3 scripts/activity.py <folder>
"""

import datetime as dt
import os
import re
import sys
import urllib.request

ACCOUNTS = ["udayanwalvekar", "udayangx", "gxt-admin"]

# GitHub's calendar, measured on github.com/udayanwalvekar on 10 Dec 2026 (Primer colour variables, px from the page)
THEMES = {
    "light": {
        "levels": ["#eff2f5", "#aceebb", "#4ac26b", "#2da44e", "#116329"],
        "cell_line": "#1f23280d", "fg": "#1f2328", "muted": "#59636e", "border": "#d1d9e0",
    },
    "dark": {
        "levels": ["#151b23", "#033a16", "#196c2e", "#2ea043", "#56d364"],
        "cell_line": "#0104090d", "fg": "#f0f6fc", "muted": "#9198a1", "border": "#3d444d",
    },
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
BOX_Y = 32          # the "N contributions in the last year" line sits above the box, 8px gap
CELL, STEP = 10, 13  # 10px squares, 3px apart, 2px corners
GRID_X, GRID_Y = 46, 35  # first square, inside the box
BOX_H = 161


def calendar(login):
    """{date: count} for the last year, as the account's public profile shows it."""
    req = urllib.request.Request(
        f"https://github.com/users/{login}/contributions",
        headers={"User-Agent": "profile-activity-graph"},
    )
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    tips = dict(re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html))
    days = {}
    for date, cell in re.findall(r'<td[^>]*data-date="([\d-]+)"[^>]*id="([^"]+)"', html):
        m = re.match(r"([\d,]+) contribution", tips.get(cell, ""))
        days[date] = int(m.group(1).replace(",", "")) if m else 0
    if not days:
        raise SystemExit(f"no calendar found for {login}")
    # If GitHub changes its markup, counts could silently read as 0: check them against the page's own total.
    # GitHub's total and its squares can disagree by a few (13 Dec 2026: gxt-admin's squares added up to 11,203, the
    # page said 11,211), so a gap of up to 1% (at least 10) is let through with a warning; a bigger one stops the run.
    stated = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    if not stated:
        raise SystemExit(f"{login}: no yearly total on the page")
    said, added = int(stated.group(1).replace(",", "")), sum(days.values())
    if abs(said - added) > max(10, said // 100):
        raise SystemExit(f"{login}: day counts add up to {added:,}, page says {said:,}")
    if said != added:
        print(f"::warning::{login}: day counts add up to {added:,}, page says {said:,} (within 1%, drawn from the days)")
    return days


def level(n, cuts):
    if n == 0:
        return 0
    return 1 + sum(n > c for c in cuts)


def draw(totals, theme):
    t = THEMES[theme]
    dates = sorted(totals)
    first = dt.date.fromisoformat(dates[0])
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)  # columns start on Sunday, as on GitHub
    weeks = (dt.date.fromisoformat(dates[-1]) - first).days // 7 + 1
    width = GRID_X + (weeks - 1) * STEP + CELL + 15  # 747 for 53 weeks, as on GitHub
    height = BOX_Y + BOX_H
    nonzero = sorted(n for n in totals.values() if n)
    cuts = [nonzero[int(len(nonzero) * q)] for q in (0.25, 0.5, 0.75)] if nonzero else [0, 0, 0]
    total = sum(totals.values())

    def text(x, y, words, colour, size=12, anchor="start"):
        return (f'<text x="{x:g}" y="{y:g}" font-family="{FONT}" font-size="{size}" fill="{colour}"'
                f'{" text-anchor=" + chr(34) + anchor + chr(34) if anchor != "start" else ""}>{words}</text>')

    def square(x, y, lv):
        return (f'<rect x="{x + .5:g}" y="{y + .5:g}" width="9" height="9" rx="1.5" fill="{t["levels"][lv]}" '
                f'stroke="{t["cell_line"]}"/>')

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        text(0, 18, f"{total:,} contributions in the last year", t["fg"], 16),
        f'<rect x=".5" y="{BOX_Y + .5}" width="{width - 1}" height="{BOX_H - 1}" rx="6" fill="none" stroke="{t["border"]}"/>',
    ]
    for label, row in (("Mon", 1), ("Wed", 3), ("Fri", 5)):
        out.append(text(15, BOX_Y + GRID_Y + row * STEP + 9, label, t["fg"]))

    # A month's name goes over the first column whose Sunday is in it; GitHub drops a name with no room (under 2 columns).
    starts = []
    for col in range(weeks):
        d = first + dt.timedelta(days=7 * col)
        if col == 0 or d.day <= 7:
            starts.append((col, d.strftime("%b")))
    for i, (col, name) in enumerate(starts):
        nxt = starts[i + 1][0] if i + 1 < len(starts) else weeks
        if nxt - col >= 2:
            out.append(text(GRID_X + col * STEP, BOX_Y + 29, name, t["fg"]))

    for date in dates:
        d = dt.date.fromisoformat(date)
        col, row = (d - first).days // 7, (d.weekday() + 1) % 7
        out.append(square(GRID_X + col * STEP, BOX_Y + GRID_Y + row * STEP, level(totals[date], cuts)))

    foot = BOX_Y + 143
    out.append(text(41, foot, " · ".join(ACCOUNTS), t["muted"]))
    out.append(text(width - 170, foot, "Less", t["muted"]))
    for i in range(5):
        out.append(square(width - 140 + i * 14, BOX_Y + 134, i))
    out.append(text(width - 70, foot, "More", t["muted"]))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: activity.py <folder>")
    totals = {}
    for login in ACCOUNTS:
        for date, n in calendar(login).items():
            totals[date] = totals.get(date, 0) + n
    for theme in THEMES:
        with open(os.path.join(sys.argv[1], f"activity-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(draw(totals, theme))


if __name__ == "__main__":
    main()
