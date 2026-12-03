#!/usr/bin/env python3
"""Seal a value into this repository's Actions secrets.

The value never touches a file, a command line argument or the network in the
clear: it arrives in the environment (or in a file this script reads and
deletes nothing), is encrypted with the repository's public key, and only the
sealed box goes over the wire.

    NVIDIA_API_KEY="nvapi-..." python tools/gh_set_secret.py NVIDIA_API_KEY
    VALUE_FILE=voices/ref.opus.b64 python tools/gh_set_secret.py VOICE_REF_B64
    VALUE_FILE=voices/ref.opus.b64 python tools/gh_set_secret.py VOICE_REF_B64 --base64

Needs pynacl (pip install pynacl) and a GitHub token in the credential
manager (git credential fill).
"""
import base64
import json
import os
import subprocess
import sys
import urllib.request

REPO = os.environ.get("GH_REPO", "rachel1hen/build-in-public")
NAME = sys.argv[1] if len(sys.argv) > 1 else "NVIDIA_API_KEY"
USE_BASE64 = "--base64" in sys.argv[2:]


def value() -> str:
    if os.environ.get("VALUE_FILE"):
        raw = open(os.environ["VALUE_FILE"], "rb").read()
        if USE_BASE64:
            return base64.b64encode(raw).decode()
        return raw.decode("utf-8").strip()
    for name in ("VALUE", "NVAPI", "NVIDIA_API_KEY"):
        if os.environ.get(name):
            return os.environ[name].strip()
    sys.exit("nothing to set: pass VALUE, NVAPI or VALUE_FILE")


def github_token() -> str:
    creds = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True, text=True,
    ).stdout
    for line in creds.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    sys.exit("no GitHub token in the credential manager")


def main() -> None:
    from nacl import encoding, public

    token = github_token()
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}

    req = urllib.request.Request(
        "https://api.github.com/repos/%s/actions/secrets/public-key" % REPO, headers=headers)
    pk = json.load(urllib.request.urlopen(req, timeout=30))

    key_obj = public.PublicKey(pk["key"].encode(), encoding.Base64Encoder())
    sealed = public.SealedBox(key_obj).encrypt(value().encode())
    body = {"encrypted_value": base64.b64encode(sealed).decode(), "key_id": pk["key_id"]}

    req = urllib.request.Request(
        "https://api.github.com/repos/%s/actions/secrets/%s" % (REPO, NAME),
        data=json.dumps(body).encode(),
        headers={**headers, "Content-Type": "application/json"},
        method="PUT",
    )
    resp = urllib.request.urlopen(req, timeout=30)
    print("PUT %s -> %s" % (NAME, resp.status))

    req = urllib.request.Request(
        "https://api.github.com/repos/%s/actions/secrets" % REPO, headers=headers)
    secrets = json.load(urllib.request.urlopen(req, timeout=30))
    print("secrets now present:", [s["name"] for s in secrets.get("secrets", [])])


if __name__ == "__main__":
    main()
