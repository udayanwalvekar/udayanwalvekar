#!/usr/bin/env python3
"""Readers for the profile: public repos (GitHub) and his line for each project (udayan.co's homepage).

build_readme.py uses these. If a source gives nothing, the reader stops the run before anything is written, so a site
change never publishes an empty list.
"""

import html
import json
import os
import re
import sys
import urllib.error
import urllib.request

USER = "udayanwalvekar"
SITE = "https://udayan.co"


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


def projects_on(page):
    """The projects one page of udayan.co lists: ({repo: (name, line)}, {name: line}, {href: line})."""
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
    return by_repo, by_name, by_href


def site_lines():
    """His line for each project on udayan.co's homepage: ({repo: (name, line)}, {name: line}, {href: line})."""
    # Since 30 Dec 2026 udayan.co itself opens as a chat and the homepage, with its project cards, lives at /website/.
    # Read that page first; if it is not there or lists no projects (the homepage is back at /), read / as before.
    for path in ("/website/", "/"):
        try:
            found = projects_on(get(SITE + path))
        except urllib.error.HTTPError:  # no such page in this arrangement
            continue
        if found[0]:
            return found
    stop("udayan.co's homepage listed no projects; nothing changed")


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
