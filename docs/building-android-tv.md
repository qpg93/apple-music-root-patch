# Deploying to an Android TV (Xiaomi/Mini LED example)

The patched APK is a normal Android package; installing it on a TV is only about
ADB or a USB drive. This guide uses the Xiaomi TV S-series (HyperOS) as the
example — other brands differ only in menu wording.

## Which version to pick

| TV base OS | Candidates by minimum SDK | Notes |
|---|---|---|
| Android 8.x / 9.x | none of the new builds | only modified old builds (≤4.8.1-class, minSdk 23) work |
| Android 10 | 5.2.1 | |
| Android 11+ | 5.2.1, 6.5.3, 7.0.0, [7.0.3](apple-music-7.0.3.md), [7.1.0](apple-music-7.1.0.md) | 7.0.3 is arm64 only. The 7.1.0 China APK includes 32/64-bit ARM and x86. Neither preview has been tested on a TV. |

Check the base OS and supported ABIs before choosing:

```bash
adb shell getprop ro.build.version.release   # e.g. "10"
adb shell getprop ro.build.version.sdk       # e.g. 29
adb shell getprop ro.product.cpu.abilist     # e.g. armeabi-v7a,armeabi
```

For Tencent MyApp's **7.1.0 (1635)**, the SDK must be at least 30 and the ABI
list must include `armeabi-v7a`, `arm64-v8a`, `x86` or `x86_64`. These are
minimum requirements, not a guarantee of launch, remote control or playback.
Keep a working 7.0.0 setup until you can test the new build.

## Step 1 — enable ADB on the TV

Firmware-dependent, but on HyperOS/MIUI-based Xiaomi TVs:

1. `Settings → About` — tap the **software version / OS version** line several
   times until "Developer options unlocked" appears.
2. `Settings → Developer options` (appears next to About) — enable
   **ADB debugging** and **Network ADB** (or "ADB over network").

## Step 2 — connect and install

From a PC on the same network:

```bash
adb connect <TV_IP>:5555          # port shown on the TV's ADB screen if not 5555
adb devices                       # should list the TV as "device"
```

For a new install or an upgrade signed by the same key, use `-r` to preserve
app data. Substitute the file appropriate for your TV; this example is for
Android 11+:

```bash
adb install -r AM-7.1.0-patched.apk
```

A different signer (including the official Apple build) prevents an in-place
upgrade. Uninstalling or rolling back can erase sign-in data and downloads.
Do not uninstall a working copy unless you are prepared for that.

Verify:

```bash
adb shell pm list packages | grep apple
adb shell am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p com.apple.android.music
adb logcat -d | grep -i -E "applemusic|android.music" | tail -20
```

The 7.1.0 China APK declares `LAUNCHER`, not `LEANBACK_LAUNCHER`. If it is
missing from the home screen, try the TV's Settings → Apps → Apple Music →
Open or the `am start` command above. Test remote navigation, sign-in and
playback separately.

## Step 3 — USB sideload (no PC)

1. Copy the APK to a FAT32/exFAT USB drive.
2. On the TV open the built-in **file manager**, select the APK. If the TV asks
   to allow installs from that source, accept (only for the file manager).
3. The same signature and data-loss caveats apply as for ADB.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `INSTALL_FAILED_OLDER_SDK` | the build's minSdk is newer than the TV's base OS (e.g. 6.5.3 on Android 10) | pick a lower version (see table) |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | an app signed with another key is present | use a matching signer, or uninstall only if losing app data is acceptable |
| `INSTALL_FAILED_NO_MATCHING_ABIS` | the APK lacks native libs for the TV's ABI | check `ro.product.cpu.abilist`; merging cannot add ABIs missing from the input |
| `Connection refused` on `adb connect` | network ADB off, or a different port | re-enable in Developer options; try the port shown on the TV screen |
| `more than one device` | phone + TV both connected | `adb -s <TV_IP>:5555 <command>` |
| App opens then closes immediately | launch or device compatibility failure | check `adb logcat` for the cause; keep the working build available |
| Login works but playback fails server-side | DRM/device attestation issue, *not* fixed by the root-check patch | the patch does not touch DRM — playback failures are typically account/region issues |

## A note on the root check on TVs

On some Xiaomi TV firmwares the *official* app fails the same `su`-path check
as a rooted device would (false positive). That is the case this patch
originally targeted: the app is not "more rooted" after patching — the app
simply stops being told that `/system/bin/su` exists.
