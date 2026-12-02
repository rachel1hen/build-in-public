"""Count the credential fields that are actually filled in a config file.

Prints field names, never values, so the count can go on screen without leaking
anything. Usage: python tools/check_keys.py <path-to-config.toml>
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CRED = re.compile(r"(api[_-]?key|apikey|token|secret|speech[_-]?key)", re.I)


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: check_keys.py <config.toml>")
        return 2
    path = Path(sys.argv[1])
    if not path.exists():
        print(f"config not found: {path}")
        return 1
    filled: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        if not CRED.search(key):
            continue
        value = value.strip().strip('"').strip("'")
        if value and value not in ("[]", "{}"):
            filled.append(key.strip())
    print(f"credential fields set: {len(filled)}")
    for key in filled:
        print(f"  {key}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
