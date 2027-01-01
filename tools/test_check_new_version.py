#!/usr/bin/env python3
"""Offline regression tests for version detection (no third-party packages)."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import check_new_version as watcher


def xiaomi_page(version, package=watcher.PACKAGE):
    return f'''<p>Android 9.9.9</p>
        <div class="info-row"><span class="k">版本号</span><span class="v">{version}</span></div>
        <div class="info-row"><span class="k">包名</span><span class="v">{package}</span></div>'''


def tencent_page(version, package=watcher.PACKAGE):
    data = {"appDetail": {"packageName": package, "versionName": version},
            "recommendations": [{"packageName": "other.app", "versionName": "9.9.9"}]}
    return f'<p>版本：9.9.9</p><script>\n    window.systemData={json.dumps(data)};\n</script>'


class ReleaseTests(unittest.TestCase):
    def test_read_only_the_current_apps_version(self):
        self.assertEqual(watcher.xiaomi_version(xiaomi_page('7.0.3')), (7, 0, 3))
        self.assertEqual(watcher.tencent_version(tencent_page('7.0.3')), (7, 0, 3))

    def test_reject_unusable_store_data(self):
        for parse, page in ((watcher.xiaomi_version, xiaomi_page),
                            (watcher.tencent_version, tencent_page)):
            for html in ('blocked', page('8.0.0-beta'), page('8.0.0', 'other.app')):
                with self.subTest(parse=parse.__name__, html=html):
                    with self.assertRaises(ValueError):
                        parse(html)
        with self.assertRaises(ValueError):
            watcher.xiaomi_version(xiaomi_page('7.0.3') + xiaomi_page('8.0.0'))

    def test_inventory(self):
        versions = watcher.known_versions(watcher.VERSIONS.read_text(encoding='utf-8'))
        self.assertIn((7, 0, 3), versions)
        self.assertIn((7, 1, 0), versions)

    def test_invalid_inventory(self):
        for text in ('{}', 'bad json', '{"versions": []}',
                     '{"versions": "7.0.3"}', '{"versions": [null]}',
                     '{"versions": ["7.0.3-beta"]}'):
            with self.subTest(text=text):
                with self.assertRaises((ValueError, KeyError, TypeError)):
                    watcher.known_versions(text)


class MainTests(unittest.TestCase):
    def run_main(self, *responses, inventory='{"versions": ["7.0.0", "7.0.3"]}'):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'versions.json'
            if inventory is not None:
                path.write_text(inventory, encoding='utf-8')
            output = io.StringIO()
            with patch.object(watcher, 'VERSIONS', path), \
                    patch.object(watcher, 'fetch', side_effect=responses) as fetch, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                code = watcher.main()
            return code, output.getvalue(), [call.args[0] for call in fetch.call_args_list]

    def test_known_or_older_release_does_not_need_fallback(self):
        for version in ('7.0.0', '7.0.3'):
            code, output, urls = self.run_main(xiaomi_page(version))
            self.assertEqual(code, 0)
            self.assertNotIn('NEW_VERSION=', output)
            self.assertEqual(urls, [watcher.XIAOMI])

    def test_new_release_uses_numeric_order(self):
        code, output, _ = self.run_main(xiaomi_page('7.10.0'),
                                        inventory='{"versions": ["7.9.0"]}')
        self.assertEqual(code, 10)
        self.assertEqual(output.splitlines()[-2:], [
            f'NEW_VERSION_SOURCE={watcher.XIAOMI}', 'NEW_VERSION=7.10.0'])

    def test_fallback_after_network_or_parse_failure(self):
        blocked = HTTPError(watcher.XIAOMI, 403, 'Forbidden', None, None)
        for response in (blocked, 'changed page layout'):
            with self.subTest(response=response):
                code, output, urls = self.run_main(response, tencent_page('7.0.4'))
                self.assertEqual(code, 10)
                self.assertIn('WARN Xiaomi App Store:', output)
                self.assertEqual(output.splitlines()[-2:], [
                    f'NEW_VERSION_SOURCE={watcher.TENCENT}', 'NEW_VERSION=7.0.4'])
                self.assertEqual(urls, [watcher.XIAOMI, watcher.TENCENT])

    def test_both_stores_unusable_never_reports_a_new_release(self):
        code, output, urls = self.run_main(TimeoutError(), 'changed page layout')
        self.assertEqual(code, 3)
        self.assertIn('version state unknown', output)
        self.assertNotIn('NEW_VERSION=', output)
        self.assertEqual(urls, [watcher.XIAOMI, watcher.TENCENT])

    def test_invalid_or_missing_inventory_skips_network(self):
        for inventory in ('{}', None):
            with self.subTest(inventory=inventory):
                code, output, urls = self.run_main(inventory=inventory)
                self.assertEqual(code, 3)
                self.assertNotIn('NEW_VERSION=', output)
                self.assertEqual(urls, [])

    def test_inventory_is_independent_of_working_directory(self):
        # Avoid network access while exercising the actual module from another cwd.
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([
                sys.executable, '-c',
                f'import sys; sys.path.insert(0, {str(watcher.VERSIONS.parent)!r}); '
                'import check_new_version as w; '
                f'w.fetch = lambda _: {xiaomi_page("7.1.0")!r}; '
                'sys.exit(w.main())',
            ], cwd=tmp, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
