#!/usr/bin/env python3
"""Exercise the downloader with synthetic data, never network requests."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import fetch_official as fetch


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)

    def run_fetch(self, version, data, *args):
        with patch.object(sys, 'argv', ['fetch_official.py', '--version', version, *args]), \
                patch.object(fetch, 'resolve_download_php', return_value='https://mirror.test/file') as resolve, \
                patch.object(fetch, 'download', side_effect=lambda url, dest: Path(dest).write_bytes(data)) as download, \
                contextlib.redirect_stdout(io.StringIO()):
            fetch.main()
        return resolve, download.call_args.args[0]

    def test_standalone_apk_skips_apkmirror(self):
        entry = fetch.KNOWN['7.1.0']
        with patch.dict(entry, sha256=hashlib.sha256(b'apk').hexdigest()):
            resolve, url = self.run_fetch('7.1.0', b'apk')
        resolve.assert_not_called()
        self.assertEqual(url, entry['apk'])
        self.assertEqual(Path('AppleMusic-7.1.0.apk').read_bytes(), b'apk')

    def test_bundle_still_uses_variant_page(self):
        entry = fetch.KNOWN['7.0.0']
        with patch.dict(entry, sha256=hashlib.sha256(b'bundle').hexdigest()):
            resolve, url = self.run_fetch('7.0.0', b'bundle')
        resolve.assert_called_once_with(entry['page'])
        self.assertEqual(url, 'https://mirror.test/file')
        self.assertEqual(Path('AppleMusic-7.0.0.apkm').read_bytes(), b'bundle')

    def test_failed_download_preserves_existing_file(self):
        out = Path('original.apk')
        out.write_bytes(b'previous')
        for data in (b'', b'wrong package'):
            with self.subTest(data=data), self.assertRaises(SystemExit):
                self.run_fetch('7.1.0', data, '--output', str(out))
            self.assertEqual(out.read_bytes(), b'previous')
            self.assertEqual(list(Path('.').iterdir()), [out])


if __name__ == '__main__':
    unittest.main()
