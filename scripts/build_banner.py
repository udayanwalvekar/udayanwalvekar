#!/usr/bin/env python3
"""Draw the profile's first row: "UDAYAN WALVEKAR" as a FIGlet "ANSI Shadow" banner in Claude Code's orange.

His picks, 10 Dec 2026: ANSI Shadow, one line on a laptop (two on a phone), "1" = blocks and shadow all orange.
Blocks are drawn as merged shapes and the shadow as thin double lines, so letters join cleanly on every computer.
The banner never changes, so it is drawn once and committed (banner/); the daily job doesn't need pyfiglet.

    pip install pyfiglet && python3 scripts/build_banner.py
"""

import html
import os
import sys

import pyfiglet

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEMES = {"light": {"ink": "#111111", "grey": "#000000", "grey_op": ".42", "rule_op": ".08", "rule": "#000000"},
          "dark": {"ink": "#ecebe6", "grey": "#a09e96", "grey_op": "1", "rule_op": ".1", "rule": "#ffffff"}}
FONTS = [  # (pyfiglet name, how to call it)
    ("ansi_shadow", "ANSI Shadow"),
    ("ansi_regular", "ANSI Regular"),
    ("graffiti", "Graffiti"),
    ("big", "Big"),
    ("slant", "Slant"),
]
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
UI = "ui-sans-serif,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def art(text, font):
    lines = [l.rstrip() for l in pyfiglet.figlet_format(text, font=font, width=1000).split("\n")]
    while lines and not lines[-1].strip():
        lines.pop()
    while lines and not lines[0].strip():
        lines.pop(0)
    return lines


def rect(x, y, w, h, fill, op="1"):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}" fill-opacity="{op}"/>'


ORANGE = "#D77757"  # Claude Code's own brand colour, rgb(215,119,87), read from the Claude Code app 10 Dec 2026
SHADOWS = {"orange": (ORANGE, "1"), "grey": None, "soft": (ORANGE, ".45")}


def draw(lines, x0, y0, cw, ch, t, block=None, shadow=None):
    """Shapes for one block of FIGlet lines with cells cw x ch."""
    out = []
    o, th = cw * 0.22, max(0.5, cw * 0.14)
    grey = shadow or (t["grey"], t["grey_op"])
    block = block or t["ink"]

    def hline(y, xa, xb):
        out.append(rect(min(xa, xb), y - th / 2, abs(xb - xa), th, *grey))

    def vline(x, ya, yb):
        out.append(rect(x - th / 2, min(ya, yb), th, abs(yb - ya), *grey))

    for r, line in enumerate(lines):
        y = y0 + r * ch
        c = 0
        while c < len(line):  # runs of full blocks become one shape, so there are no seams
            if line[c] == "█":
                s = c
                while c < len(line) and line[c] == "█":
                    c += 1
                out.append(rect(x0 + s * cw, y, (c - s) * cw + 0.01, ch + 0.01, block))
                continue
            ch_ = line[c]
            x = x0 + c * cw
            cx, cy = x + cw / 2, y + ch / 2
            if ch_ == "═":
                hline(cy - o, x, x + cw); hline(cy + o, x, x + cw)
            elif ch_ == "║":
                vline(cx - o, y, y + ch); vline(cx + o, y, y + ch)
            elif ch_ == "╔":
                hline(cy - o, cx - o, x + cw); vline(cx - o, cy - o, y + ch); hline(cy + o, cx + o, x + cw); vline(cx + o, cy + o, y + ch)
            elif ch_ == "╗":
                hline(cy - o, x, cx + o); vline(cx + o, cy - o, y + ch); hline(cy + o, x, cx - o); vline(cx - o, cy + o, y + ch)
            elif ch_ == "╚":
                hline(cy + o, cx - o, x + cw); vline(cx - o, y, cy + o); hline(cy - o, cx + o, x + cw); vline(cx + o, y, cy - o)
            elif ch_ == "╝":
                hline(cy + o, x, cx + o); vline(cx + o, y, cy + o); hline(cy - o, x, cx - o); vline(cx - o, y, cy - o)
            elif ch_ != " ":
                out.append(f'<text x="{x:.2f}" y="{y + ch * 0.76:.2f}" fill="{t["ink"]}">{html.escape(ch_)}</text>')
            c += 1
    return "".join(out)


def banner(font, layout, theme, colour=None):
    """layout: desk1 (one line, 820 wide), desk2 (two lines, 820), phone (two lines, 320)."""
    t = THEMES[theme]
    width = 320 if layout == "phone" else 820  # laptop: the profile rows' width (his "make it bigger", 10 Dec)
    blocks = [art("UDAYAN WALVEKAR", font)] if layout == "desk1" else [art("UDAYAN", font), art("WALVEKAR", font)]
    cols = max(len(l) for b in blocks for l in b)
    cw = width / cols
    ch = cw * 2
    gap = ch * 0.6
    body, y = [], 0
    for b in blocks:
        if colour:
            body.append(draw(b, 0, y, cw, ch, t, ORANGE, SHADOWS[colour]))
        else:
            body.append(draw(b, 0, y, cw, ch, t))
        y += len(b) * ch + gap
    h = y - gap
    style = (f"<style>text{{font-family:{MONO};font-size:{cw / 0.6:.2f}px;font-weight:600}}"
             "@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
             ".in{animation:rise .55s cubic-bezier(.2,.7,.2,1) both}"
             "@media (prefers-reduced-motion:reduce){.in{animation:none}}</style>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h:.0f}" viewBox="0 0 {width} {h:.2f}">'
            f'{style}<g class="in">{"".join(body)}</g></svg>')



if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "banner"), exist_ok=True)
    for layout, name in (("desk1", "desk"), ("phone", "phone")):
        for theme in THEMES:
            with open(os.path.join(ROOT, "banner", f"{name}-{theme}.svg"), "w") as f:
                f.write(banner("ansi_shadow", layout, theme, "orange"))
    print("drew banner/")
