# Apple Music 7.1.0 — Tencent MyApp (China)

**Static checks passed. Not tested on a phone or TV.** This standalone APK
requires **Android 11 (API 30)**. A different store's 7.1.0 package may have a
different minimum SDK or set of native libraries.

## Reference file

| Property | Verified value |
|---|---|
| Source | [Tencent MyApp listing](https://a.app.qq.com/o/simple.jsp?pkgname=com.apple.android.music) · [APK on Tencent's CDN](https://imtt.dd.qq.com/sjy.00022/sjy.00004/16891/apk/65F47B34C9478E4E7D3B40E443FC6F54.apk) |
| Package | `com.apple.android.music`, version `7.1.0`, versionCode `1635` |
| Input | 226,868,422 bytes, SHA-256 `2e7dfc5312c2bd95456200e54104f82a435205fe64a30eb2a6f636521a61f8a6` |
| Signer | Apple Inc, APK Signature Scheme v2 |
| Certificate SHA-256 | `88ba590ec2e1ea33c4458daf59489faee2cef297a9b4071e18cf82ef531100aa` |
| minSdk / targetSdk | 30 / 36 |
| Native libraries | 25 each for `armeabi-v7a`, `arm64-v8a`, `x86` and `x86_64` |

The file digest identifies this exact download. The signing certificate is a
separate check: `apksigner` verified the input and its signer matches
[Apple's published fingerprint](https://music.apple.com/.well-known/assetlinks.json).
The version code and SDK levels above come from the APK manifest, not the store page.

## Reproduce the checks

From the repository root, with Android SDK Build Tools on `PATH`:

```bash
python3 tools/fetch_official.py --version 7.1.0
apksigner verify --verbose --print-certs AppleMusic-7.1.0.apk
aapt2 dump badging AppleMusic-7.1.0.apk

./tools/build_patched_apk.sh AppleMusic-7.1.0.apk AM-7.1.0-patched.apk
uv run --with androguard python tools/verify_patched_apk.py AM-7.1.0-patched.apk
dexdump -c AM-7.1.0-patched.apk
zipalign -c -P 16 4 AM-7.1.0-patched.apk
apksigner verify --verbose --print-certs AM-7.1.0-patched.apk
apksigner verify --verbose --min-sdk-version 21 AM-7.1.0-patched.apk
```

No split merge was necessary. Of the 6,315 input entries, only `classes2.dex`
changed: one path string and the DEX header's SHA-1 and Adler-32 fields. The
manifest and all 100 native libraries matched the input. The output uses a
**debug certificate**, not Apple's. The final command checks v1/v2/v3 including
legacy JAR signing; it does not lower the app's minimum SDK. The v1 check warns
about unsigned metadata under `META-INF/`; v2 and v3 verified successfully.

## TV limitations

The manifest includes `LAUNCHER` but not `LEANBACK_LAUNCHER`. The app may be
absent from a TV home screen even after a successful install. Check launch,
remote navigation, sign-in and playback on your device before replacing a
working setup. Keep a known-working 7.0.0 build available; Android may require
an uninstall (which erases local app data) to downgrade. See the
[TV guide](building-android-tv.md) for SDK, ABI and launch checks.
