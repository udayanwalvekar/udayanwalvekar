#!/usr/bin/env python3
"""Draw one contribution graph that adds up several GitHub accounts.

Reads each account's public contribution calendar (github.com/users/<name>/contributions, no token needed),
adds the counts day by day, and prints an SVG in the same look as the gitlyy graph steipete uses
(dark card, green scale, the count written in each square).

    python3 scripts/activity.py > activity.svg
"""

import datetime as dt
import re
import sys
import urllib.request

ACCOUNTS = ["udayanwalvekar", "udayangx", "gxt-admin"]

# gitlyy's look, measured from its SVG on 9 Dec 2026
BG, CARD_LINE, ACCENT, BLUE, GREY = "#0d1117", "#30363d", "#39d353", "#58a6ff", "#8b949e"
LEVELS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
NUMBER_INK = {0: (GREY, ".55"), 1: ("#e6edf3", "1"), 2: ("#e6edf3", "1"), 3: (BG, "1"), 4: (BG, "1")}
NUMBER_SIZE = {1: "17.36", 2: "16.24", 3: "14", 4: "11"}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif"
X0, Y0, STEP, CELL = 52, 84, 34, 28
HEIGHT = 366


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
    stated = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    if not stated or int(stated.group(1).replace(",", "")) != sum(days.values()):
        raise SystemExit(f"{login}: day counts add up to {sum(days.values())}, page says {stated and stated.group(1)}")
    return days


def level(n, cuts):
    if n == 0:
        return 0
    return 1 + sum(n > c for c in cuts)


def main():
    totals = {}
    for login in ACCOUNTS:
        for date, n in calendar(login).items():
            totals[date] = totals.get(date, 0) + n

    dates = sorted(totals)
    first = dt.date.fromisoformat(dates[0])
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)  # columns start on Sunday, as on GitHub
    nonzero = sorted(n for n in totals.values() if n)
    cuts = [nonzero[int(len(nonzero) * q)] for q in (0.25, 0.5, 0.75)] if nonzero else [0, 0, 0]
    total = sum(totals.values())
    width = X0 + ((dt.date.fromisoformat(dates[-1]) - first).days // 7) * STEP + CELL + 30  # 1878 for 53 weeks

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{HEIGHT}" viewBox="0 0 {width} {HEIGHT}">',
        f"<style>.t{{font:600 14px {FONT}}}.b{{font:500 11px {FONT}}}</style>",
        f'<rect width="{width}" height="{HEIGHT}" fill="{BG}" rx="8"/>',
        f'<rect width="{width}" height="3" fill="{ACCENT}" rx="8"/>',
        f'<circle cx="32" cy="28" r="5" fill="{ACCENT}" opacity=".2"/><circle cx="32" cy="28" r="2.5" fill="{ACCENT}"/>',
        f'<text x="42" y="32" class="t" fill="{BLUE}">Contributions</text>',
        f'<rect x="{width - 184}" y="14" width="160" height="22" rx="11" fill="{ACCENT}" opacity=".12"/>',
        f'<text x="{width - 104}" y="29" text-anchor="middle" class="b" fill="{ACCENT}">{total:,} contributions</text>',
        f'<line x1="24" y1="60" x2="{width - 24}" y2="60" stroke="{CARD_LINE}" stroke-width=".5"/>',
    ]
    for label, row in (("Mon", 1), ("Wed", 3), ("Fri", 5)):
        out.append(f'<text x="42" y="{Y0 + row * STEP + 18}" text-anchor="end" font-family="{FONT}" font-size="11" fill="{GREY}">{label}</text>')

    labelled = set()  # a month's name goes over the first column whose top day falls in it
    for date in dates:
        d = dt.date.fromisoformat(date)
        col, row = (d - first).days // 7, (d.weekday() + 1) % 7
        x, y = X0 + col * STEP, Y0 + row * STEP
        month = (d.year, d.month)
        if month not in labelled and (row == 0 or date == dates[0]):
            out.append(f'<text x="{x}" y="74" font-family="{FONT}" font-size="10" fill="{GREY}">{d.strftime("%b")}</text>')
            labelled.add(month)
        n = totals[date]
        lv = level(n, cuts)
        ink, op = NUMBER_INK[lv]
        out.append(
            f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{LEVELS[lv]}"><title>{date}: {n}</title></rect>'
            f'<text x="{x + CELL / 2:g}" y="{y + 16.8:g}" text-anchor="middle" font-family="monospace" '
            f'font-size="{NUMBER_SIZE[min(len(str(n)), 4)]}" font-weight="700" fill="{ink}" opacity="{op}" pointer-events="none">{n}</text>'
        )

    out.append(f'<text x="52" y="350" font-family="{FONT}" font-size="11" fill="{GREY}">Less</text>')
    for i, colour in enumerate(LEVELS):
        out.append(f'<rect x="{88 + i * 31}" y="340" width="26" height="26" rx="3" fill="{colour}"/>')
    out.append(f'<text x="249" y="350" font-family="{FONT}" font-size="11" fill="{GREY}">More</text>')
    out.append("</svg>")
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
