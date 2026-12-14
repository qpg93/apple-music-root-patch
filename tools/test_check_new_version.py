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

import check_new_version as watcher


class ReleaseTests(unittest.TestCase):
    def test_highest_stable_release(self):
        html = '''
        <a href="/apple-music-7-0-0-release/">old</a>
        <a href="/apple-music-7-0-3-2-release/">variant</a>
        <a href="/apple-music-7-0-3-release/">duplicate</a>
        <a href="/apple-music-7-1-0-beta-release/">beta</a>
        <a href="/apple-music-7-1-0-beta-2-release/">beta 2</a>
        <a href="/apple-music-8-0-0-rc-release/">rc</a>
        '''
        self.assertEqual(watcher.latest_release(html), (7, 0, 3))

    def test_numeric_order(self):
        self.assertEqual(watcher.latest_release(
            '/apple-music-7-9-0-release/ /apple-music-7-10-0-release/'), (7, 10, 0))

    def test_no_stable_releases(self):
        for html in ('blocked', '/apple-music-8-0-0-beta-release/'):
            with self.subTest(html=html):
                self.assertIsNone(watcher.latest_release(html))

    def test_inventory(self):
        self.assertIn((7, 0, 3), watcher.known_versions(
            watcher.VERSIONS.read_text(encoding='utf-8')))

    def test_invalid_inventory(self):
        for text in ('{}', 'bad json', '{"versions": []}',
                     '{"versions": "7.0.3"}', '{"versions": [null]}',
                     '{"versions": ["7.0.3-beta"]}'):
            with self.subTest(text=text):
                with self.assertRaises((ValueError, KeyError, TypeError)):
                    watcher.known_versions(text)


class MainTests(unittest.TestCase):
    def run_main(self, html='', error=None, inventory=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'versions.json'
            if inventory is not None:
                path.write_text(inventory, encoding='utf-8')
            output = io.StringIO()
            with patch.object(watcher, 'VERSIONS', path), \
                    patch.object(watcher, 'fetch', return_value=html, side_effect=error), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                code = watcher.main()
            return code, output.getvalue()

    def test_known_or_older_release(self):
        for version in ('7-0-0', '7-0-3'):
            code, output = self.run_main(
                f'/apple-music-{version}-release/',
                inventory=json.dumps({'versions': ['7.0.0', '7.0.3']}))
            self.assertEqual(code, 0)
            self.assertNotIn('NEW_VERSION=', output)

    def test_new_release(self):
        code, output = self.run_main('/apple-music-7-0-4-release/',
                                     inventory='{"versions": ["7.0.3"]}')
        self.assertEqual(code, 10)
        self.assertEqual(output.splitlines()[-1], 'NEW_VERSION=7.0.4')

    def test_unknown_never_reports_a_new_release(self):
        cases = [dict(error=OSError('403 Forbidden')),
                 dict(html='changed page layout'),
                 dict(html='/apple-music-7-0-4-release/'),
                 dict(html='/apple-music-7-0-4-release/', inventory='{}')]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                code, output = self.run_main(**kwargs)
                self.assertEqual(code, 3)
                self.assertNotIn('NEW_VERSION=', output)

    def test_inventory_is_independent_of_working_directory(self):
        # Avoid network access while exercising the actual module from another cwd.
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([
                sys.executable, '-c',
                f'import sys; sys.path.insert(0, {str(watcher.VERSIONS.parent)!r}); '
                'import check_new_version as w; '
                'w.fetch = lambda _: "/apple-music-7-0-3-release/"; '
                'sys.exit(w.main())',
            ], cwd=tmp, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
