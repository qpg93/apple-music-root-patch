#!/usr/bin/env python3
"""Equal-length binary patch of a su-path string inside an APK's dex files.

Usage:
    patch_dex.py <old> <new> <in.apk> <out.apk>

Behaviour:
  * old/new must have the same UTF-8 byte length (dex constant-pool-safe)
  * exactly ONE occurrence must be present across all dex entries; anything
    else is an error (silent mass-swap is never attempted)
  * refresh the modified DEX's SHA-1 and Adler-32 header fields before signing
  * entries that were ZIP-STORED stay ZIP-STORED; the rest are re-deflated
  * non-dex entries are copied byte-for-byte

Exit codes: 0 = patched, 2 = usage, 1 = invariant violated.
"""
import hashlib
import sys
import zipfile
import zlib


def refresh_header(dex):
    # Standalone standard DEX only. 041 containers can have multiple headers.
    versions = (b'035\0', b'037\0', b'038\0', b'039\0', b'040\0')
    if (len(dex) < 112 or dex[:4] != b'dex\n' or dex[4:8] not in versions
            or int.from_bytes(dex[32:36], 'little') != len(dex)
            or int.from_bytes(dex[36:40], 'little') != 112):
        raise ValueError('unsupported or truncated DEX')
    data = bytearray(dex)
    data[12:32] = hashlib.sha1(data[32:]).digest()
    # The checksum also covers the newly computed SHA-1 field.
    data[8:12] = zlib.adler32(data[12:]).to_bytes(4, 'little')
    return data


def patch_apk(src, dst, old, new):
    if len(old.encode()) != len(new.encode()):
        raise ValueError(f"old ({old!r}) and new ({new!r}) must be equal UTF-8 byte length")
    old_b, new_b = old.encode(), new.encode()

    with zipfile.ZipFile(src) as zin:
        hits = {}
        for info in zin.infolist():
            if info.filename.endswith(".dex"):
                count = zin.read(info).count(old_b)
                if count:
                    hits[info] = count
        total = sum(hits.values())
        if total != 1:
            raise ValueError(
                f"invariant violated: expected exactly 1 '{old}' occurrence in dexes, found {total}: {hits}"
            )
        target = next(iter(hits))
        updated = refresh_header(zin.read(target).replace(old_b, new_b))
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
            for info in zin.infolist():
                data = updated if info is target else zin.read(info)
                keep = zipfile.ZIP_STORED if info.compress_type == zipfile.ZIP_STORED else zipfile.ZIP_DEFLATED
                zout.writestr(info, data, keep)
    return {target.filename: 1}


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    old, new, src, dst = sys.argv[1:5]
    try:
        patched = patch_apk(src, dst, old, new)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print("patched entries: " + ", ".join(f"{k} ({v}x)" for k, v in patched.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
