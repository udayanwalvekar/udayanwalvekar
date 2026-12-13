#!/usr/bin/env python3
"""Readers for the profile: public repos (GitHub) and his line for each project (udayan.co's homepage).

Since 10 Dec 2026 the README is drawn by profile_rows.py, which uses these readers. main() below refreshed the earlier
markdown README between markers; that README is gone, so main() now stops at "no markers" and changes nothing.

What it did:

- Start Here and Current Projects: which public repos show and their order come from GitHub (most recently
  pushed first), with live star counts. Each project's line is read from udayan.co's homepage, so his words
  live in one place. How each project is grouped and its emoji are in profile.json.
- Latest Writing: the newest articles listed on udayan.co/writing/.

Each list sits between <!-- NAME:START --> and <!-- NAME:END --> in README.md; everything else is left alone.
If a source gives nothing, the script stops and writes nothing, so a site change never publishes an empty list.

    python3 scripts/refresh_readme.py          (GITHUB_TOKEN is used when set)
"""

import html
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER = "udayanwalvekar"
SITE = "https://udayan.co"
WRITING_COUNT = 5


def get(url, api=False):
    headers = {"User-Agent": "profile-readme"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read().decode("utf-8")


def plain(fragment):
    """Visible text of an HTML fragment, with the site's non-breaking hyphens made ordinary."""
    text = html.unescape(re.sub(r"<[^>]+>", "", fragment)).replace("‑", "-")
    return " ".join(text.split())


def md(text):
    """Text safe to put inside a markdown list line or link: brackets, tags and emphasis marks kept literal."""
    return re.sub(r"([\\`*_\[\]<>])", r"\\\1", text)


def stop(message):
    print(f"::error::{message}")
    sys.exit(1)


def capitalise(line):
    """Sentence case for a line shown on its own; a first word like macOS, iOS or GitHub is kept as written."""
    word = line.split()[0]
    return line if any(c.isupper() for c in word[1:]) or word[:1].islower() and word[1:2].isupper() else line[0].upper() + line[1:]


def site_lines():
    """His line for each project on udayan.co's homepage: ({repo: (name, line)}, {name: line}, {href: line})."""
    page = get(SITE + "/")
    by_repo, by_name, by_href = {}, {}, {}
    # The 9 Dec homepage: "Name, line" rows.
    rows = re.findall(
        r'<a class="home-row[^"]*"[^>]*href="([^"]+)"[^>]*><span class="home-name"[^>]*>([^<]+)'
        r'<span class="home-note"[^>]*><span class="home-comma"[^>]*>, </span>((?:(?!</a>).)*?)</span></span>',
        page,
        re.S,
    )
    # The 12 Dec homepage (Alfred look): a card per project in the Projects band, name in <h3>, line in <p>.
    band = re.search(r'<section[^>]*\bid="projects"[^>]*>(.*?)</section>', page, re.S)
    rows += re.findall(
        r'<a class="h-card"[^>]*href="([^"]+)"[^>]*>(?:(?!</a>).)*?<h3[^>]*>((?:(?!</h3>).)*)</h3>'
        r'\s*<p[^>]*>((?:(?!</p>).)*)</p>\s*</a>',
        band.group(1) if band else "",
        re.S,
    )
    for href, name, line in rows:
        name, line = plain(name), plain(line)
        if not name or not line:
            continue
        line = capitalise(line)
        by_name[name] = line
        by_href[href] = line
        m = re.match(rf"https://github\.com/{USER}/([^/?#]+)/?$", href)
        if m:
            by_repo[m.group(1)] = (name, line)
    if not by_repo:
        stop("udayan.co's homepage listed no projects; nothing changed")
    return by_repo, by_name, by_href


def public_repos(skip):
    repos = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&sort=pushed", api=True))
    shown = [r for r in repos if not r["private"] and not r["fork"] and not r["archived"] and r["name"] not in skip]
    if not shown:
        stop("GitHub listed no public repos; nothing changed")
    return shown


def description_line(repo):
    """The first sentence of the repo's GitHub description, for a project udayan.co doesn't list yet."""
    text = " ".join((repo.get("description") or "").split())
    if not text:
        return None
    first = re.split(r"(?<!\be\.g\.)(?<!\bi\.e\.)(?<=[.!?])\s+", text)[0].rstrip(". ")  # "e.g. x" stays whole
    return capitalise(first) if first else None


def projects(config):
    """[(repo, title, emoji, group, line, stars)] in GitHub's order (most recently pushed first).

    Every public project shows (his words, 10 Dec 2026: "Not all the projects are written. That's not a good
    thing."): its line comes from udayan.co's homepage, or from its GitHub description until the site has one."""
    by_repo, by_name, by_href = site_lines()
    out = []
    for repo in public_repos(set(config["skip"])):
        name, stars = repo["name"], repo["stargazers_count"]
        known = config["projects"].get(name) or {}
        title = known.get("title") or (by_repo.get(name) or (name, None))[0]
        line = (
            (by_repo.get(name) or (None, None))[1]
            or by_href.get(known.get("site_href"))
            or by_name.get(title)
        )
        if not line and known and known.get("line") != "github":
            stop(f"udayan.co has no line for {title} ({name}); nothing changed")  # its row changed or went away
        if not line:
            line = description_line(repo)
            if line:
                print(f"::notice::udayan.co has no line for {title} ({name}); showing its GitHub description")
        if not line:
            print(f"::warning::{name} has no udayan.co line and no GitHub description, so it isn't shown")
            continue
        out.append((name, title, known.get("emoji", config["new_project_emoji"]),
                    known.get("group", config["groups"][-1]), line, stars))
    if not out:
        stop("no project has a line; nothing changed")
    return out


def start_here(config, rows):
    by_repo = {r[0]: r for r in rows}
    lines = []
    for name in config["start_here"]:
        if name not in by_repo:
            stop(f"Start Here project {name} isn't public or has no line; nothing changed")
        _, title, emoji, _, line, stars = by_repo[name]
        count = f" ({stars:,} stars)" if stars >= config["stars_from"] else ""
        lines.append(f"- {emoji} **[{md(title)}](https://github.com/{USER}/{name})**{count} - {md(line)}")
    return "\n".join(lines)


def project_groups(config, rows):
    parts = []
    for group in config["groups"]:
        members = [r for r in rows if r[3] == group]
        if not members:
            continue
        parts.append(f"### {group}\n")
        parts.extend(f"- {e} **[{md(t)}](https://github.com/{USER}/{n})** - {md(l)}" for n, t, e, _, l, _ in members)
        parts.append("")
    return "\n".join(parts).rstrip()


def writing():
    page = get(SITE + "/writing/")
    found = re.findall(
        r'<li><a href="(/writing/[^"]+/)"[^>]*><span class="writing-title"[^>]*><span class="tip-anchor"[^>]*>'
        r'((?:(?!</a>).)*?)<span class="tip"',
        page,
        re.S,
    )
    articles = [(SITE + href, plain(title)) for href, title in found if plain(title)]
    if not articles:
        stop("udayan.co/writing/ listed no articles; nothing changed")
    return "\n".join(f"- [{md(title)}]({url})" for url, title in articles[:WRITING_COUNT])


def fill(readme, name, body):
    pattern = re.compile(rf"(<!-- {name}:START -->\n).*?(\n<!-- {name}:END -->)", re.S)
    if not pattern.search(readme):
        stop(f"README.md has no {name} markers; nothing changed")
    return pattern.sub(lambda m: m.group(1) + body + m.group(2), readme)


def main():
    with open(os.path.join(ROOT, "profile.json"), encoding="utf-8") as f:
        config = json.load(f)
    path = os.path.join(ROOT, "README.md")
    with open(path, encoding="utf-8") as f:
        readme = f.read()
    rows = projects(config)
    new = fill(readme, "START-HERE", start_here(config, rows))
    new = fill(new, "PROJECTS", project_groups(config, rows))
    new = fill(new, "WRITING", writing())
    if new == readme:
        print("README unchanged")
        return
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(new)
    os.replace(path + ".tmp", path)
    print("README refreshed")


if __name__ == "__main__":
    main()
