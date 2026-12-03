#!/usr/bin/env python3
"""Make an episode about a repository.

Everything the episode shows is real: the facts come from the GitHub API, the
terminal in the video runs the very commands that fetch them, and the picture
in the terminal is a screenshot of the repository's own page. The only thing
written by a model is the script - the words - and even those are checked
against the facts before they are used.

    python tools/write_video.py --repo anthropics/claude-code
    python tools/write_video.py --from-shortlist --episode ep02

Needs NVIDIA_API_KEY for the script, GITHUB_TOKEN for the facts, and
playwright for the screenshot. The screenshot falls back to GitHub's own
preview image when the browser cannot reach the page.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

UA = {"User-Agent": "build-in-public/1.0", "Accept": "application/vnd.github+json"}
NIM_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
# The small model first: it answers a short script in one go, while the big
# ones spend the budget reasoning and come back with nothing.
NIM_MODELS = [
    os.environ.get("NIM_MODEL", ""),
    "nvidia/nemotron-3.5-bolt-e4b",
    "z-ai/glm-5.3-flash",
    "mistralai/mistral-large-4-1t-a52b",
]

RULES = """Write the words for a short developer video about a GitHub repository.
The whole script is spoken in about half a minute, so it must be short.
- hook: at most seven words. It states the payoff, it does not tease and it does
  not ask a question.
- what: one or two short sentences. What the project is and what it does.
- steps: three strings of at most nine words each. Three things a viewer can do
  with it, each one a concrete action.
- needs: one short sentence. What it takes to use it.
- close: one short sentence. A comment ask with one word in it.
The whole script must be under forty words. Use only the facts you are given:
a command, a number or a name may only appear if it is in the facts. Never
invent an install command. Do not write a word like "Try?" on its own.
Return JSON only."""

WORD_BUDGET = 45


def github(path: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN", "") or os.environ.get("GH_TOKEN", "")
    headers = dict(UA)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request("https://api.github.com" + path, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def readme_text(owner: str, name: str) -> str:
    try:
        data = github(f"/repos/{owner}/{name}/readme")
        return base64.b64decode(data.get("content", "")).decode("utf-8", "replace")
    except Exception:
        return ""


def repo_facts(owner: str, name: str) -> dict:
    repo = github(f"/repos/{owner}/{name}")
    try:
        topics = github(f"/repos/{owner}/{name}/topics").get("names", [])
    except Exception:
        topics = []
    readme = readme_text(owner, name)
    install = ""
    for line in readme.splitlines():
        if re.search(r"\b(pip install|npm install|npm i |brew install|go install|cargo install|uv add)\b", line):
            install = line.strip().strip("`").strip()
            break
    return {
        "repo": f"{owner}/{name}",
        "url": repo.get("html_url", ""),
        "stars": repo.get("stargazers_count", 0),
        "description": repo.get("description") or "",
        "language": repo.get("language") or "",
        "topics": topics or [],
        "license": (repo.get("license") or {}).get("spdx_id", ""),
        "pushed_at": repo.get("pushed_at", ""),
        "install": install,
        "readme_head": "\n".join(readme.splitlines()[:40]),
    }


def nim_script(facts: dict) -> dict:
    """The words, from a model that can see the facts.

    The models are tried in order: the first one that returns a complete script
    wins. A model that spends its whole budget reasoning returns nothing, and
    that is a normal outcome, not a failure.
    """
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        sys.exit("NVIDIA_API_KEY is not set - no key, no script")

    prompt = (
        f"Repository: {facts['repo']}\n"
        f"Stars: {facts['stars']}\n"
        f"Description: {facts['description']}\n"
        f"Language: {facts['language']}\n"
        f"License: {facts['license']}\n"
        f"Topics: {', '.join(facts['topics'])}\n"
        f"Install command: {facts['install']}\n"
        f"Top of the README:\n{facts['readme_head'][:2500]}\n\n"
        "Write the script as JSON with the keys hook, what, steps, needs, close."
    )
    last = ""
    for model in [m for m in NIM_MODELS if m]:
        body = {
            "model": model,
            "max_tokens": 2500,
            "messages": [
                {"role": "system", "content": RULES},
                {"role": "user", "content": prompt},
            ],
        }
        request = urllib.request.Request(
            NIM_URL, data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                data = json.load(response)
        except urllib.error.HTTPError as exc:
            last = f"{model}: http {exc.code}"
            print(f"[script] {model} refused ({exc.code})", flush=True)
            continue
        text = data["choices"][0]["message"].get("content") or ""
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end < 0:
            last = f"{model}: no json"
            print(f"[script] {model} answered with nothing usable", flush=True)
            continue
        script = json.loads(text[start:end + 1])
        missing = [k for k in ("hook", "what", "steps", "needs", "close") if k not in script]
        if missing:
            last = f"{model}: missing {missing}"
            print(f"[script] {model} left out {missing}", flush=True)
            continue
        print(f"[script] {model} wrote it", flush=True)
        return script
    sys.exit(f"no model wrote a script ({last})")


def screenshot(url: str, out_png: Path) -> str:
    """A picture of the repository's own page. The fallback is its preview card."""
    try:
        from playwright.sync_api import sync_playwright

        out_png.parent.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 1280, "height": 1700})
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3500)
            page.screenshot(path=str(out_png))
            browser.close()
        return str(out_png)
    except Exception as exc:
        print(f"[shot] the browser failed ({type(exc).__name__}), using the preview card")
        owner, _, name = url.rstrip("/").replace("https://github.com/", "").partition("/")
        card = out_png.with_name(out_png.stem + "-card.png")
        try:
            request = urllib.request.Request(
                f"https://opengraph.githubassets.com/{owner}/{name}", headers={"User-Agent": UA["User-Agent"]})
            with urllib.request.urlopen(request, timeout=30) as response:
                card.parent.mkdir(parents=True, exist_ok=True)
                card.write_bytes(response.read())
            return str(card)
        except Exception:
            return ""


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def script_words(script: dict) -> int:
    pieces = [script.get("hook", ""), script.get("what", ""),
              script.get("needs", ""), script.get("close", "")]
    pieces += list(script.get("steps", []))
    return len(" ".join(pieces).split())


def fact_check(script: dict, facts: dict) -> list[str]:
    """Drop any step that names a command the repository does not have.

    A model will happily invent an install line. The facts carry the real one,
    so a step that names a command which is not in the README is dropped rather
    than published.
    """
    readme = (facts.get("readme_head", "") + " " + facts.get("install", "")).lower()
    kept = []
    for step in script.get("steps", []):
        commands = re.findall(r"\b(pip install|npm install|npm i |brew install|go install|cargo install|uv add|git clone)\b[^\s,.;]*",
                              step.lower())
        if commands and not any(cmd in readme for cmd in commands):
            print(f"[facts] dropping a step with a command the repo does not have: {step[:60]}")
            continue
        kept.append(step)
    script["steps"] = kept
    return kept


def trim_script(script: dict, facts: dict) -> dict:
    """Make the script fit the window this channel publishes in."""
    fact_check(script, facts)
    close = clean(script.get("close", ""))
    if len(close.split()) < 4 or not close.endswith((".", "!", "?")):
        script["close"] = 'Comment "SKILL" if you want more like this.'
    if script_words(script) <= WORD_BUDGET:
        return script
    # drop the longest step first, then the last sentence of "what"
    steps = sorted(script.get("steps", []), key=len, reverse=True)
    while steps and script_words(script) > WORD_BUDGET:
        script["steps"] = [s for s in script["steps"] if s is not steps[0]]
        steps.pop(0)
    what = clean(script.get("what", ""))
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", what) if s]
    if sentences:
        script["what"] = sentences[0]
    return script


def build_spec(episode: str, facts: dict, script: dict, shot: str, mascot: str) -> dict:
    """The episode: words, real commands, and the picture of the repository."""
    owner, _, name = facts["repo"].partition("/")
    api = f"https://api.github.com/repos/{owner}/{name}"
    beats = [
        {
            "say": clean(script["hook"]).rstrip(".") + ".",
            "caption": clean(script["hook"]).rstrip(".") + ".",
            "cmd": f"curl -s {api} | jq -r '\"stars: \\(.stargazers_count)  language: \\(.language)  license: \\(.license.spdx_id)\"'",
            "label": "the repository",
            "dwell": 0.6,
        },
    ]
    if shot:
        beats[0]["image"] = shot

    what = clean(script["what"])
    steps = [clean(s) for s in script["steps"]][:3]
    needs = clean(script["needs"])
    close = clean(script["close"])

    beats.append({
        "say": what,
        "caption": what,
        "cmd": f"curl -s {api}/readme | jq -r .content | base64 -d | head -14",
        "label": "what it does",
        "dwell": 0.5,
    })
    step_commands = [
        f"curl -s {api}/topics | jq -r '.names | join(\", \")'",
        f"curl -s {api}/readme | jq -r .content | base64 -d | grep -m3 -iE 'install|usage|example'",
        f"curl -s {api}/releases | jq -r '.[0].tag_name // \"no release yet\"'",
    ]
    for i, step in enumerate(steps):
        beats.append({
            "say": step,
            "caption": step,
            "cmd": step_commands[i % len(step_commands)],
            "label": "what you can do",
            "dwell": 0.4,
        })
    beats.append({
        "say": needs,
        "caption": needs,
        "cmd": f"curl -s {api} | jq -r '\"license: \\(.license.spdx_id)  pushed: \\(.pushed_at)\"'",
        "label": "what it needs",
        "dwell": 0.5,
    })
    beats.append({
        "say": close,
        "caption": close,
        "dwell": 0.6,
    })

    return {
        "id": episode,
        "title": f"{facts['repo']} | {clean(script['hook']).rstrip('.')}",
        "mascot": mascot,
        "beats": beats,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="", help="owner/name")
    ap.add_argument("--from-shortlist", action="store_true", help="take the top of the shortlist")
    ap.add_argument("--episode", default="ep02")
    ap.add_argument("--mascot", default="portrait")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    if args.repo:
        owner, _, name = args.repo.partition("/")
    else:
        files = sorted((ROOT / "episodes" / "discover").glob("*.json"))
        if not files:
            sys.exit("no shortlist - run the discovery job first")
        shortlist = json.loads(files[-1].read_text(encoding="utf-8"))["shortlist"]
        rows = [r for r in shortlist if r.get("repo")]
        if not rows:
            sys.exit("the shortlist holds no repositories")
        owner, _, name = rows[0]["repo"].partition("/")

    print(f"[facts] {owner}/{name}", flush=True)
    facts = repo_facts(owner, name)
    print(f"        {facts['stars']} stars, {facts['language']}, {facts['license']}", flush=True)

    print("[script] asking the model", flush=True)
    script = trim_script(nim_script(facts), facts)
    print(f"        {script_words(script)} words", flush=True)

    shot = screenshot(facts["url"], ROOT / "episodes" / args.episode / "repo.png")
    print(f"[shot] {shot or 'none'}", flush=True)

    spec = build_spec(args.episode, facts, script, shot, args.mascot)
    out = Path(args.out) if args.out else ROOT / "episodes" / args.episode / "spec.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {out}", flush=True)

    for beat in spec["beats"]:
        print(f"  {beat.get('cmd', '')[:70]}")
        print(f"    {beat['say'][:90]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
