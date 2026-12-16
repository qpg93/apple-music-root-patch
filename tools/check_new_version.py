#!/usr/bin/env python3
"""Check public Android store listings for a newer Apple Music release.

Exit codes:
    0   up to date
    10  a newer version exists (last stdout line: NEW_VERSION=<x.y.z>)
    3   no store returned usable version metadata, or the inventory is invalid;
        state is unknown — fail the workflow, but do not open a release issue

Used by .github/workflows/version-watch.yml (daily cron).
"""
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
import urllib.request

PACKAGE = "com.apple.android.music"
XIAOMI = f"https://app.mi.com/details?id={PACKAGE}"
TENCENT = f"https://a.app.qq.com/o/simple.jsp?pkgname={PACKAGE}"
VERSIONS = Path(__file__).with_name("known_versions.json")
UA = "apple-music-root-patch-version-watch/1.0 (+https://github.com/qpg93/apple-music-root-patch)"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", errors="replace")


def version_tuple(version):
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError("expected a stable version in x.y.z format")
    return tuple(map(int, version.split('.')))


def xiaomi_version(html):
    # Read the app's labelled metadata, not numbers in descriptions or links.
    fields = {}
    for label, value in re.findall(
        r'<div class="info-row">\s*<span class="k">\s*(包名|版本号)\s*</span>\s*'
        r'<span class="v">([^<>]+)</span>\s*</div>', html
    ):
        if label in fields:
            raise ValueError("duplicate app metadata field")
        fields[label] = value.strip()
    if fields.get("包名") != PACKAGE:
        raise ValueError("Apple Music package metadata not found")
    return version_tuple(fields.get("版本号"))


def tencent_version(html):
    # systemData also contains recommendations, so use only the main appDetail.
    match = re.search(r'^\s*window\.systemData\s*=\s*(?=\{)', html, re.MULTILINE)
    if not match:
        raise ValueError("app metadata not found")
    data, _ = json.JSONDecoder().raw_decode(html[match.end():])
    app = data.get("appDetail")
    if not isinstance(app, dict) or app.get("packageName") != PACKAGE:
        raise ValueError("Apple Music package metadata not found")
    return version_tuple(app.get("versionName"))


def known_versions(inventory_text):
    """Load the explicit inventory, including documented non-universal builds.

    This is a detection baseline, not a claim of device-tested compatibility.
    """
    versions = json.loads(inventory_text)["versions"]
    if not isinstance(versions, list) or not versions:
        raise ValueError("versions must be a non-empty list")
    return {version_tuple(version) for version in versions}


def main():
    try:
        known = known_versions(VERSIONS.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"WARN could not load version inventory: {e}", file=sys.stderr)
        return 3

    for name, url, parse in (("Xiaomi App Store", XIAOMI, xiaomi_version),
                             ("Tencent MyApp", TENCENT, tencent_version)):
        try:
            latest = parse(fetch(url))
        except (OSError, HTTPException, ValueError) as e:
            print(f"WARN {name}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        break
    else:
        print("WARN no store returned a version; version state unknown (no issue will be opened)")
        return 3

    latest_s = ".".join(map(str, latest))
    print(f"latest on {name}: {latest_s}")
    print(f"known in inventory: {', '.join('.'.join(map(str, k)) for k in sorted(known))}")
    if latest > max(known):
        print(f"NEW_VERSION_SOURCE={url}")
        print(f"NEW_VERSION={latest_s}")
        return 10
    print("no newer version on this store")
    return 0


if __name__ == "__main__":
    sys.exit(main())
