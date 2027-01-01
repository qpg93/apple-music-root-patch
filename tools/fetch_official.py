#!/usr/bin/env python3
"""Download an official Apple Music APK or APKMirror bundle.

Usage:
    fetch_official.py --version 7.1.0                 # flat APK from Tencent MyApp
    fetch_official.py --version 5.2.1                 # APKMirror bundle
    fetch_official.py --url <variant-download-page>   # APKMirror variant page

Options:
    --output FILE      destination (default: AppleMusic-<version>.apk or .apkm)
    --sha256 HEX       verify the download against this digest (the known-version
                       table verifies automatically)

APKMirror anti-bot notes (learned the hard way, see docs/downloading-official.md):
  * session cookies must be kept across hops (307 "thank_you_invalid_referer" otherwise)
  * hop 2 requires the *exact variant page URL* as Referer, not the app's dir
  * keys are single-use; every fresh variant-page fetch yields a fresh key
"""
import argparse
import gzip
import hashlib
import http.cookiejar
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

BASE = "https://www.apkmirror.com"
APKM_REF = BASE + "/apk/apple/apple-music/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

# Pin each reference file, not just its version. 'page' is an APKMirror
# variant page; 'apk' is a direct link to a standalone APK.
KNOWN = {
    "5.2.1": {
        "page": ("https://www.apkmirror.com/apk/apple/apple-music/"
                 "apple-music-5-2-1-release/apple-music-5-2-1-android-apk-download/"),
        "sha256": "1d74cea9d0d6a7c77bf4d004197be52e9e14110414255caa3825142fc19b7962",
    },
    "6.5.3": {
        "page": ("https://www.apkmirror.com/apk/apple/apple-music/"
                 "apple-music-6-5-3-release/apple-music-6-5-3-android-apk-download/"),
        "sha256": "a0494d1aac72f9d7901683b9da7df0afe46fae56ac5ad4070c7e265567eabd89",
    },
    "7.0.0": {
        "page": ("https://www.apkmirror.com/apk/apple/apple-music/"
                 "apple-music-7-0-0-release/apple-music-7-0-0-android-apk-download/"),
        "sha256": "08219d7f9ab143e4ca5858964c630e8b197881eff0e8dff0742cdc7510bf4b1c",
    },
    "7.1.0": {
        "apk": ("https://imtt.dd.qq.com/sjy.00022/sjy.00004/16891/apk/"
                "65F47B34C9478E4E7D3B40E443FC6F54.apk"),
        "sha256": "2e7dfc5312c2bd95456200e54104f82a435205fe64a30eb2a6f636521a61f8a6",
    },
}

_JAR = http.cookiejar.CookieJar()

def _opener():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_JAR))

def fetch_text(url, referer=APKM_REF, retries=3):
    """GET url with UA + cookies; returns text."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Referer": referer,
                "Accept": "text/html,*/*",
            })
            with _opener().open(req, timeout=45) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
            return data.decode("utf-8", errors="replace")
        except (urllib.error.URLError, OSError) as e:
            last = e
            print(f"[!] attempt {attempt}/{retries} failed: {e}", file=sys.stderr)
    raise RuntimeError(f"could not fetch {url}: {last}")


def resolve_download_php(page_url):
    """variant page -> button key -> download.php link (fresh single-use key)."""
    page = fetch_text(page_url)
    m = re.search(r'href="([^"]*/download/\?key=[0-9a-f]+)"', page)
    if not m:
        raise RuntimeError("no download button found on the variant page (layout changed?)")
    btn = m.group(1)
    if btn.startswith("/"):
        btn = BASE + btn
    hop2 = fetch_text(btn, referer=page_url)          # exact page referer is required
    m = re.search(r'href="(/wp-content/themes/APKMirror/download\.php\?[^"]+)"', hop2)
    if not m:
        raise RuntimeError("no download.php link after hop 2 (cookies/referer rejected, "
                           "or APKMirror changed the flow)")
    return BASE + m.group(1)


def download(url, dest):
    """Use APKMirror's session only for its own download endpoint."""
    mirror = url.startswith(BASE + "/")
    if shutil.which("curl"):
        cmd = ["curl", "-fsSL", "--retry", "3", "--connect-timeout", "15", "-A", UA]
        if mirror:
            cmd += ["-e", APKM_REF]
            cookie_hdr = "; ".join(f"{c.name}={c.value}" for c in _JAR)
            if cookie_hdr:
                cmd += ["-H", f"Cookie: {cookie_hdr}"]
        cmd += ["-o", dest, url]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"curl failed: {proc.stderr.strip()}")
    else:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        if mirror:
            req.add_header("Referer", APKM_REF)
        with _opener().open(req, timeout=60) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f, length=1 << 20)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--version", help="known version key: " + ", ".join(KNOWN))
    src.add_argument("--url", help="URL of the variant download page (...-android-apk-download/)")
    ap.add_argument("--output", help="destination file")
    ap.add_argument("--sha256", help="expected sha256 (optional for --version)")
    args = ap.parse_args()

    if args.version:
        if args.version not in KNOWN:
            sys.exit(f"ERROR: unknown version {args.version}; known: {', '.join(KNOWN)}")
        entry = KNOWN[args.version]
        expect = entry["sha256"]
        if args.sha256 and args.sha256.lower() != expect:
            ap.error("--sha256 conflicts with the pinned digest for this version")
        ext = "apk" if "apk" in entry else "apkm"
        out = args.output or f"AppleMusic-{args.version}.{ext}"
    else:
        entry = {"page": args.url}
        expect = args.sha256
        out = args.output or "apple-music.apkm"

    if "apk" in entry:
        url = entry["apk"]
    else:
        print(f"[*] resolving {entry['page']}")
        url = resolve_download_php(entry["page"])
    print(f"[*] downloading {out}")
    # A failed transfer or a changed store file must not destroy a good copy.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(out))) as tmp:
        partial = os.path.join(tmp, "download")
        download(url, partial)
        if not os.path.exists(partial) or os.path.getsize(partial) == 0:
            sys.exit("ERROR: download is empty or missing")
        digest = sha256_file(partial)
        print(f"[*] {out}: {os.path.getsize(partial)} bytes, sha256 {digest}")
        if expect and digest != expect.lower():
            sys.exit(f"ERROR: sha256 mismatch (expected {expect}); download discarded")
        os.replace(partial, out)
    print("[OK] done")


if __name__ == "__main__":
    main()
