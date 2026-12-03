#!/usr/bin/env python3
"""Find what to make a video about.

Every source here is free and needs no key of its own. The GitHub search runs
with the runner's own token, Hacker News and arXiv are open APIs, and the news
feed is RSS. Nothing in this script can run out of quota.

The compatibility test is the point: a repository only qualifies if its tree
actually holds a SKILL.md or a .claude/ directory, so it works with Claude Code
or ships an agent config of its own. A repository that merely mentions Claude in
its README does not pass.

    python tools/discover.py --days 7 --min-stars 20
    python tools/discover.py --out episodes/discover/2026-12-03.json

Standard library only, so a CI runner needs no pip install.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

UA = {"User-Agent": "build-in-public/1.0", "Accept": "application/json"}
QUERIES = [
    "claude code in:name,description,readme",
    "claude skills in:name,description,readme",
    "SKILL.md in:readme claude",
    "mcp server claude in:name,description,readme",
    "anthropic agent in:name,description,readme",
]


def get_json(url: str, headers: dict | None = None, timeout: int = 30):
    request = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def get_text(url: str, timeout: int = 30) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def github_repos(token: str, since: str, min_stars: int) -> list[dict]:
    """Repositories created recently that talk about Claude Code or its skills."""
    seen: dict[str, dict] = {}
    for query in QUERIES:
        q = urllib.parse.quote(f"{query} created:>{since} stars:>{min_stars}")
        url = f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page=30"
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            data = get_json(url, headers)
        except urllib.error.HTTPError as exc:
            print(f"[github] {query}: {exc.code}", flush=True)
            continue
        for repo in data.get("items", []):
            seen[repo["full_name"]] = repo
    return list(seen.values())


def tree_has_skill(token: str, repo: dict) -> tuple[bool, str]:
    """Does the repository hold a SKILL.md or a .claude/ directory?

    That is the compatibility test, and it is cheap: one tree request.
    """
    full_name = repo["full_name"]
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for branch in (repo.get("default_branch") or "main",):
        url = f"https://api.github.com/repos/{full_name}/git/trees/{urllib.parse.quote(branch)}?recursive=1"
        try:
            data = get_json(url, headers)
        except urllib.error.HTTPError as exc:
            if exc.code == 409:
                continue
            return False, ""
        paths = [entry["path"] for entry in data.get("tree", []) if entry.get("type") == "blob"]
        skills = [p for p in paths if p.endswith("SKILL.md")]
        if skills:
            return True, skills[0]
        if any(p.startswith(".claude/") for p in paths):
            return True, ".claude/"
    return False, ""


def hacker_news() -> list[dict]:
    """Show HN and the front page, filtered for AI tooling."""
    out = []
    for tag, query in (("story", "claude"), ("show_hn", "claude"), ("story", "agent")):
        url = ("http://hn.algolia.com/api/v1/search_by_date?tags=" + tag +
               "&query=" + urllib.parse.quote(query) + "&hitsPerPage=20")
        try:
            data = get_json(url)
        except Exception:
            continue
        for hit in data.get("hits", []):
            title = hit.get("title") or ""
            if not title:
                continue
            out.append({
                "source": "hackernews",
                "title": title,
                "url": hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                "points": hit.get("points") or 0,
                "discussion": f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
            })
    return out


def arxiv() -> list[dict]:
    """The last week's AI papers."""
    url = ("http://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.CL"
           "&sortBy=submittedDate&sortOrder=descending&max_results=20")
    try:
        body = get_text(url)
    except Exception:
        return []
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", body, re.S):
        title = re.search(r"<title>(.*?)</title>", entry, re.S)
        link = re.search(r"<id>(.*?)</id>", entry, re.S)
        published = re.search(r"<published>(.*?)</published>", entry, re.S)
        summary = re.search(r"<summary>(.*?)</summary>", entry, re.S)
        if not title:
            continue
        clean = lambda s: re.sub(r"\s+", " ", s).strip()
        out.append({
            "source": "arxiv",
            "title": clean(title.group(1)),
            "url": clean(link.group(1)) if link else "",
            "date": clean(published.group(1)) if published else "",
            "summary": clean(summary.group(1))[:400] if summary else "",
        })
    return out


def news() -> list[dict]:
    """Google News RSS for the subject."""
    out = []
    for query in ("Claude Code", "Claude skills", "AI agents"):
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(query) +
               "&hl=en-US&gl=US&ceid=US:en")
        try:
            body = get_text(url)
        except Exception:
            continue
        for item in re.findall(r"<item>(.*?)</item>", body, re.S)[:15]:
            title = re.search(r"<title>(.*?)</title>", item, re.S)
            link = re.search(r"<link>(.*?)</link>", item, re.S)
            pub = re.search(r"<pubDate>(.*?)</pubDate>", item, re.S)
            if not title:
                continue
            clean = lambda s: re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s, flags=re.S).strip()
            out.append({
                "source": "news",
                "title": clean(title.group(1)),
                "url": clean(link.group(1)) if link else "",
                "published": clean(pub.group(1)) if pub else "",
            })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--min-stars", type=int, default=20)
    ap.add_argument("--limit", type=int, default=12, help="how many to keep in the shortlist")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN", "") or os.environ.get("GH_TOKEN", "")
    since = (datetime.date.today() - datetime.timedelta(days=args.days)).isoformat()

    repos = github_repos(token, since, args.min_stars)
    print(f"[github] {len(repos)} candidates from the last {args.days} days", flush=True)

    qualified = []
    for repo in sorted(repos, key=lambda r: r.get("stargazers_count", 0), reverse=True):
        ok, where = tree_has_skill(token, repo)
        if not ok:
            continue
        qualified.append({
            "source": "github",
            "repo": repo["full_name"],
            "url": repo["html_url"],
            "stars": repo.get("stargazers_count", 0),
            "description": repo.get("description") or "",
            "language": repo.get("language") or "",
            "pushed_at": repo.get("pushed_at", ""),
            "compat": where,
            "why": f"holds {where}",
        })
        if len(qualified) >= args.limit * 2:
            break
    print(f"[github] {len(qualified)} pass the skill test", flush=True)

    others = hacker_news() + arxiv() + news()
    for item in others:
        item.setdefault("stars", item.get("points", 0))
    others.sort(key=lambda x: x.get("stars", 0), reverse=True)

    shortlist = (qualified[:args.limit] + others[:args.limit])[: args.limit * 2]
    today = datetime.date.today().isoformat()
    body = {
        "date": today,
        "since": since,
        "counts": {
            "github_candidates": len(repos),
            "github_compatible": len(qualified),
            "news_and_papers": len(others),
        },
        "shortlist": shortlist,
    }
    out = Path(args.out) if args.out else ROOT / "episodes" / "discover" / f"{today}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(shortlist)} entries to {out}", flush=True)

    for entry in shortlist[:8]:
        label = entry.get("repo") or entry.get("title", "")[:60]
        print(f"  {label}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
