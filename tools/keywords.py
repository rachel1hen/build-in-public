"""Work out what developers are actually searching for, and cluster it.

The search-suggest endpoint is the public autocomplete that YouTube and Google
share - the same data a keyword tool reads - and it costs no API quota and no
account. The YouTube search API cannot be used for this: a search costs 100
units of a daily quota that a busy upload day has already spent.

    python tools/keywords.py
    python tools/keywords.py --stem "claude code " --stem "ai youtube "
"""
from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

SUGGEST_URL = "https://suggestqueries.google.com/complete/search?client=firefox&q={}"
LETTERS = tuple("abcdefghijklmnopqrstuvwxyz0123456789")

DEFAULT_STEMS = [
    "claude code ",
    "claude code how ",
    "claude code for ",
    "claude code is ",
    "claude code can ",
    "claude code in ",
    "claude code vs ",
    "claude code with ",
    "claude code workflow ",
    "ai youtube ",
    "ai video ",
    "ai youtube automation ",
    "faceless youtube channel ",
    "youtube automation ",
    "make youtube videos with ai ",
    "money printer ",
]

# Words that carry no topic on their own, so they are not clusters.
STOPWORDS = {
    "the", "a", "an", "is", "are", "do", "does", "it", "to", "for", "with",
    "you", "your", "my", "i", "in", "on", "of", "and", "or", "not", "me",
    "what", "how", "why", "when", "where", "which", "who", "can", "will",
    "would", "should", "use", "using", "make", "best", "free", "vs", "than",
    "that", "this", "these", "those", "there", "have", "has", "get", "need",
    "code", "claude", "ai", "video", "youtube", "channel", "automation",
}


def http_get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def collect(stems: list[str]) -> dict[str, list[str]]:
    completions: dict[str, list[str]] = {}
    for stem in stems:
        for letter in LETTERS:
            try:
                raw = http_get(SUGGEST_URL.format(urllib.parse.quote(stem + letter)))
                data = json.loads(raw)
            except Exception:
                continue
            for item in (data[1] if len(data) > 1 and data[1] else []):
                item = item.strip()
                if item:
                    completions.setdefault(item, []).append(stem)
    return completions


def cluster_by_last_word(completions: dict[str, list[str]]) -> list[dict]:
    """Group by the trailing noun: 'why do trees survive' groups under survive."""
    groups: dict[str, list[str]] = {}
    for phrase in completions:
        words = phrase.lower().split()
        topic = ""
        for word in reversed(words):
            if word not in STOPWORDS and not word.isdigit():
                topic = word
                break
        if not topic:
            continue
        groups.setdefault(topic, []).append(phrase)
    rows = [
        {"topic": topic, "count": len(set(phrases)),
         "examples": sorted(set(phrases))[:8]}
        for topic, phrases in groups.items()
    ]
    rows.sort(key=lambda r: -r["count"])
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stem", action="append", help="a stem to expand")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    stems = args.stem or DEFAULT_STEMS

    print(f"expanding {len(stems)} stems")
    completions = collect(stems)
    rows = cluster_by_last_word(completions)
    print(f"{len(completions)} distinct completions, {len(rows)} clusters")

    out_dir = Path(args.out) if args.out else Path(__file__).resolve().parent.parent / "research"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = date.today().isoformat()
    payload = {"measured": stamp, "stems": stems,
               "completions": completions, "clusters": rows}
    (out_dir / f"suggest_{stamp}.json").write_text(
        json.dumps(payload, indent=1), encoding="utf-8"
    )
    print("\ntop clusters:")
    for row in rows[:25]:
        print(f"  {row['count']:>4}  {row['topic']:<22} {'; '.join(row['examples'][:2])}")
    print(f"\nwritten to {out_dir / f'suggest_{stamp}.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
