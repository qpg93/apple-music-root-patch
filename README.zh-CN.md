# Apple Music Root Patch

[![CI](https://github.com/qpg93/apple-music-root-patch/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/qpg93/apple-music-root-patch/actions/workflows/ci.yml)
[![版本监控](https://github.com/qpg93/apple-music-root-patch/actions/workflows/version-watch.yml/badge.svg?branch=main)](https://github.com/qpg93/apple-music-root-patch/actions/workflows/version-watch.yml)

[English](README.md) | [日本語](README.ja.md) | [Français](README.fr.md) | **简体中文**

Android 版 Apple Music「**root 检测**」的工程研究记录与构建工具。
**本仓库不托管任何 APK 文件。** 这里只有脚本、补丁技术和文档；官方应用需要
你自己下载，并在本地应用补丁。

本项目最初受 [arabaizzet 的仓库](https://github.com/arabaizzet/Apple-Music-for-Rooted-Devices)
（分发修改版 Apple Music 4.8.1）启发。由于原仓库已停止更新，现已成为一个独立项目，
围绕同样的技术做成一份*操作指南*：文档化、工具化，并确认在 Apple Music
**5.2.1、6.5.3、7.0.0** 上无需修改即可适用。

## 背景

自 v4.7（2024 年 3 月）起，Apple Music for Android 一旦认为设备已 root 就拒绝运行。
受影响的场景包括：

- 真正 root 的设备，`su` 位于被检查的路径中；
- 误判的正规设备——例如部分**小米电视**，官方应用启动即退出。

## root 检测的原理

逆向细节（smali 反汇编、各版本的类名对应）见
[`docs/root-detection-analysis.md`](docs/root-detection-analysis.md)。简而言之，
应用的 `Application` 类执行等价于以下的检查：

```java
boolean isDeviceRooted() {
    return helperCheck()                     // ("test-keys", /system/app/Superuser.apk, /system/xbin/su)
        || new File("/system/bin/su").exists();
}
```

辅助检查链在正规系统上本来就会通过；真正导致被拦截的，是
`new File("/system/bin/su").exists()` 这一判断。

### 补丁内容

把 dex 常量池中 14 字节的字符串 `/system/bin/su` 替换成**等长**的不存在路径：

```
/system/bin/su   →   /system/b1n/su        ("bin" → "b1n")
```

等长替换无需重新编译 smali。脚本会更新被修改的 DEX 文件头中的 SHA-1 和
Adler-32，再对 APK 做 zipalign 并重新签名。如果旧包未通过 `dexdump -c`，
请用官方原包重新构建。

最初的 4.8.1 修改版用的是同样的思路，替换为
`/system/bin/applemusicwizzeyeren`（字符串更长，因此必须重新编译 smali）。

**没有改动的东西：** 不碰 DRM、不绕过订阅、不动其他任何内容。
使用该应用仍然需要真实的 Apple ID 和有效的 Apple Music 订阅。

## 自行构建补丁版 APK

### 前置条件

- JDK 17+（只需要 `java`，无需编译 Java 源码）
- [APKEditor 1.4.x](https://github.com/REAndroid/APKEditor/releases) —— 把官方
  `.apkm` 包中的 base APK 与配置 split 合并成单一 universal APK
- [uber-apk-signer 1.3.x](https://github.com/patrickfav/uber-apk-signer/releases) ——
  zipalign + v1/v2/v3 签名（自动生成调试密钥）
- （可选，用于校验）Python 3 与 `uv`，或 `pip install androguard`

构建脚本会在缺少时自动下载两个 JAR。若不确定环境是否就绪，先运行
`./tools/doctor.sh`。

### 1. 获取官方安装包

```bash
python3 tools/fetch_official.py --version 7.1.0
```

7.1.0 从腾讯应用宝下载单一 APK，表中其他版本从 APKMirror 下载 `.apkm`。
脚本在保存前会核对下表中的 SHA-256。[手动下载说明](docs/downloading-official.md)。

| 版本 | versionCode | 需要 Android | 来源 / 格式 | 原包 SHA-256 |
|---|---|---|---|---|
| 5.2.1 | 1545 | 10.0 (API 29) | [release](https://www.apkmirror.com/apk/apple/apple-music/apple-music-5-2-1-release/) | `1d74cea9d0d6a7c77bf4d004197be52e9e14110414255caa3825142fc19b7962` |
| 6.5.3 | 1599 | 11.0 (API 30) | [release](https://www.apkmirror.com/apk/apple/apple-music/apple-music-6-5-3-release/) | `a0494d1aac72f9d7901683b9da7df0afe46fae56ac5ad4070c7e265567eabd89` |
| 7.0.0 | 1614 | 11.0 (API 30) | [release](https://www.apkmirror.com/apk/apple/apple-music/apple-music-7-0-0-release/) | `08219d7f9ab143e4ca5858964c630e8b197881eff0e8dff0742cdc7510bf4b1c` |
| 7.1.0 | 1635 | 11.0 (API 30) | [腾讯应用宝 / APK](https://a.app.qq.com/o/simple.jsp?pkgname=com.apple.android.music) | `2e7dfc5312c2bd95456200e54104f82a435205fe64a30eb2a6f636521a61f8a6` |

**[7.1.0 国区版](docs/apple-music-7.1.0.md)** 支持 32 位和 64 位的 ARM、x86，
已核实原包的 Apple 签名，构建产物也通过了静态校验。它没有声明电视桌面入口，
安装后可能不显示在首页。尚未实机验证启动、遥控器操作、登录和播放，建议保留
可用的 7.0.0。[电视安装说明](docs/building-android-tv.md) · [7.0.3 arm64 测试版](docs/apple-music-7.0.3.md)。

### 2. 执行构建

```bash
./tools/build_patched_apk.sh AppleMusic-7.1.0.apk AM-7.1.0-patched.apk
```

脚本流程：合并安装包 → 对 dex 中的 `/system/bin/su` 做二进制补丁 → 输出补丁数量 →
zipalign 并签名。若补丁数量不等于 1，脚本会明确报错退出。若输入本身已是单一 APK，
会自动跳过合并步骤。

### 3. 校验（可选但推荐）

```bash
uv run --with androguard python tools/verify_patched_apk.py AM-7.1.0-patched.apk
```

检查包名/版本、旧字符串是否已消失、替换后的字符串是否存在，以及是否带有
v1+v2+v3 签名。

### 4. 安装

首次安装或同签名升级可用 `-r`。签名不同（例如已装 Apple 官方版）时不能直接覆盖。
卸载会清除登录信息和本地下载，请确认后再操作。

```bash
adb install -r AM-7.1.0-patched.apk
```

也可以把 APK 拷到设备上，用文件管理器安装（请先允许文件管理器的
「安装未知应用」权限）。

## 仓库结构

```
tools/fetch_official.py          下载应用宝 APK 或 APKMirror 安装包，校验 SHA-256
tools/test_fetch_official.py     下载与校验的离线回归测试
tools/doctor.sh                  构建前环境检查（java/python/curl/磁盘空间）
tools/build_patched_apk.sh       合并 → 二进制补丁 → 签名流水线
tools/patch_dex.py               字符串补丁本体（供上面的脚本调用）
tools/test_patch_dex.py          补丁逻辑自测（不需要任何 Apple 代码）
tools/verify_patched_apk.py      构建后校验（androguard）
tools/locate_root_check.py       dex 扫描器，定位 su 路径检查点
tools/check_new_version.py       将安卓应用商店显示的版本与清单比对
tools/known_versions.json        已记录版本（含 7.1.0 国区版），不代表均已实机验证
tools/test_check_new_version.py  版本检测离线回归测试
docs/root-detection-analysis.md  完整逆向结论、各版本类/方法对应表
docs/building-android-tv.md      电视侧载指南与故障排查（小米示例）
docs/downloading-official.md     APKMirror 下载链路与反爬说明
DISCLAIMER.md                    完整免责声明
```

CI 在每次 push 时离线测试补丁、下载和版本检测逻辑（`.github/workflows/ci.yml`）。
每日定时工作流（`.github/workflows/version-watch.yml`）优先查询小米应用商店，页面无法访问
或解析时改查腾讯应用宝。这两个渠道都列在 [Apple 中国的 Apple Music 页面](https://www.apple.com.cn/apple-music/)，
上架时间可能晚于其他地区或渠道。查到的版本高于 `tools/known_versions.json` 中的最高版本时，
工作流会创建带检查清单的 issue。监控只读取版本信息，不依赖 APKMirror，也不下载 APK。

两个渠道都查不到版本，或本地版本清单无效时，工作流会失败并在运行摘要中显示原因，
不会误报为“已是最新”，也不会创建新版 issue。新版本完成来源、签名和补丁校验后再加入
清单，同时在文档中注明架构限制和实机测试状态；清单不等同于下载器支持列表。

脚本与文档采用 MIT 许可（`LICENSE`）；Apple Music 的二进制文件既未包含、
也不会由本仓库分发。

## 法律声明

**请完整阅读 [`DISCLAIMER.md`](DISCLAIMER.md)。** 摘要：本仓库只包含脚本与文档，
不含任何 Apple 二进制文件。本项目是与 Apple 无关的、未经审计的研究，仅修改一处
14 字节的诊断用字符串；不涉及 DRM、订阅校验或任何内容保护机制。构建并安装补丁版
APK 是你的决定与责任，需自行遵守当地法律、Apple 条款与设备保修政策。不提供任何
形式的担保。
