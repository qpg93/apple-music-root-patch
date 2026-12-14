#!/usr/bin/env python3
"""Check APKMirror for a newer Apple Music release than the ones we know.

Exit codes:
    0   up to date
    10  a newer version exists (last stdout line: NEW_VERSION=<x.y.z>)
    3   could not fetch/parse the release index or version inventory;
        state is unknown — fail the workflow, but do not open a release issue

Used by .github/workflows/version-watch.yml (daily cron).
"""
import json
from pathlib import Path
import re
import sys
import urllib.request

INDEX = "https://www.apkmirror.com/apk/apple/apple-music/"
VERSIONS = Path(__file__).with_name("known_versions.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", errors="replace")


def latest_release(html):
    """Highest non-beta x.y.z from release hrefs."""
    found = []
    # Match the whole release slug so beta/RC suffixes cannot pass as stable.
    for slug in re.findall(r'apple-music-([^/"\s<>]+)-release/', html):
        match = re.fullmatch(r'(\d+)-(\d+)-(\d+)(?:-\d+)?', slug)
        if match:
            found.append(tuple(int(g) for g in match.groups()))
    return max(found) if found else None


def known_versions(inventory_text):
    """Load the explicit inventory, including documented non-universal builds.

    This is a detection baseline, not a claim of device-tested compatibility.
    """
    versions = json.loads(inventory_text)["versions"]
    if not isinstance(versions, list) or not versions:
        raise ValueError("versions must be a non-empty list")
    result = set()
    for version in versions:
        if not isinstance(version, str) or not re.fullmatch(r'\d+\.\d+\.\d+', version):
            raise ValueError(f"invalid version: {version!r}")
        result.add(tuple(map(int, version.split('.'))))
    return result


def main():
    try:
        html = fetch(INDEX)
    except Exception as e:
        print(f"WARN could not fetch index: {type(e).__name__}: {e}", file=sys.stderr)
        print("WARN version state unknown (no issue will be opened)")
        return 3

    latest = latest_release(html)
    if not latest:
        print("WARN could not parse any release from the index (layout changed?)")
        return 3

    try:
        known = known_versions(VERSIONS.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"WARN could not load version inventory: {e}", file=sys.stderr)
        return 3
    latest_s = ".".join(map(str, latest))
    print(f"latest on APKMirror : {latest_s}")
    print(f"known in inventory  : {', '.join('.'.join(map(str, k)) for k in sorted(known))}")
    if latest > max(known):
        print(f"NEW_VERSION={latest_s}")
        return 10
    print("up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
