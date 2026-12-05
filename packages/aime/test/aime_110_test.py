"""AIME 1.0.10: host Flatpak updater routing, and Check 3rd Party Sources search."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))

import update_ui
import updatecheck
from local_ai import sources


def _bundle_argv(path):
    return updatecheck.flatpak_bundle_argv(path)


class FlatpakUpdaterTests(unittest.TestCase):
    def test_host_routing_and_path_rewrite_in_sandbox(self):
        bundle = '/var/data/aime/updates/current.flatpak'
        raw = _bundle_argv(bundle)
        self.assertTrue(updatecheck.command_is_user_level(raw))
        with mock.patch.dict(os.environ, {'AIME_FLATPAK': '1', 'HOME': '/home/alice'}):
            wrapped = updatecheck.host_flatpak_argv(raw)
        self.assertEqual(wrapped[:3], ['/usr/bin/flatpak-spawn', '--host', 'flatpak'])
        self.assertEqual(
            wrapped[-1],
            '/home/alice/.var/app/io.github.venuspcs.AIME/data/aime/updates/current.flatpak',
        )
        self.assertTrue(updatecheck.command_is_user_level(wrapped))

    def test_already_host_path_kept_as_is(self):
        host_bundle = '/home/alice/.var/app/io.github.venuspcs.AIME/data/aime/updates/current.flatpak'
        with mock.patch.dict(os.environ, {'AIME_FLATPAK': '1', 'HOME': '/home/alice'}):
            wrapped = updatecheck.host_flatpak_argv(_bundle_argv(host_bundle))
        self.assertEqual(wrapped[-1], host_bundle)

    def test_off_sandbox_uses_plain_flatpak(self):
        raw = updatecheck.flatpak_remote_argv('flathub')
        with mock.patch.object(updatecheck, 'in_flatpak', return_value=False):
            self.assertEqual(updatecheck.host_flatpak_argv(raw), raw)

    def test_list_user_remotes_wraps_in_sandbox(self):
        fake = mock.Mock(stdout='flathub https://dl.flathub.org/repo/\n', returncode=0)
        with mock.patch.dict(os.environ, {'AIME_FLATPAK': '1'}), mock.patch('update_ui.subprocess.run', return_value=fake) as run:
            remotes = update_ui.list_user_remotes()
        self.assertEqual(remotes, [{'name': 'flathub', 'url': 'https://dl.flathub.org/repo/'}])
        called_argv = run.call_args[0][0]
        self.assertEqual(called_argv[:3], ['/usr/bin/flatpak-spawn', '--host', 'flatpak'])
        self.assertIn('remotes', called_argv)

    def test_install_flatpak_uses_host_argv(self):
        from local_ai import install as inst
        path = os.path.join(os.path.dirname(__file__), '..', 'desktop', 'local_ai', 'install.py')
        text = Path(path).read_text()
        self.assertIn('subprocess.run(host_argv(argv)', text)
        self.assertTrue(hasattr(inst, 'host_argv'))


class ThirdPartySourcesTests(unittest.TestCase):
    def test_collect_disabled_makes_no_network_call(self):
        def refuse_fetch(_url):
            raise AssertionError('network should not be called when disabled')

        self.assertEqual(sources.collect_third_party(False, refuse_fetch), [])
        self.assertEqual(sources.collect_third_party_checked(False, refuse_fetch), ([], ''))

    def test_collect_surfaces_error_and_uses_cache_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = os.path.join(tmp, 'catalog.json')
            sources.write_cache([{'name': 'CachedTool', 'source': 'MCP Registry'}], cache)

            def broken_fetch(_url):
                raise RuntimeError('network down')

            tools, err = sources.collect_third_party_checked(True, fetch=broken_fetch, cache_file=cache)
            self.assertEqual(len(tools), 1)
            self.assertEqual(tools[0]['name'], 'CachedTool')
            self.assertIn('network down', err)

    def test_page_toggle_search_and_ranking(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        os.environ.setdefault('AIME_GUI_NOSINGLE', '1')
        os.environ.setdefault('AIME_NO_MIGRATE', '1')
        td = tempfile.mkdtemp()
        os.environ['AIME_CONFIG_DIR'] = td + '/cfg'
        os.environ['AIME_DATA_DIR'] = td + '/data'
        os.environ['XDG_DATA_HOME'] = td + '/data'
        os.environ['XDG_CONFIG_HOME'] = td + '/config'
        os.environ['HOME'] = td + '/home'
        os.environ['OLLAMA_HOST'] = '127.0.0.1:1'
        os.makedirs(td + '/cfg', exist_ok=True)
        os.makedirs(td + '/home', exist_ok=True)
        import json
        json.dump({'jarvis': {'enabled': False}}, open(td + '/cfg/config.json', 'w'))

        from PyQt6.QtWidgets import QApplication
        from local_ai.page import LocalAiPage

        app = QApplication.instance() or QApplication([])
        mocked = [
            {'id': 'flatpak:zeta', 'name': 'ZetaFlat', 'kind': 'flatpak', 'summary': 'z', 'license': 'GPL',
             'license_text': 'z', 'size_bytes': 0, 'size_label': 'Flatpak', 'source': 'Flathub',
             'fit_status': 'ok', 'fit_reason': 'desktop app from Flathub'},
            {'id': 'mcp:alpha', 'name': 'AlphaMcp', 'kind': 'mcp', 'summary': 'a', 'license': 'MIT',
             'license_text': 'a', 'size_bytes': 0, 'size_label': 'npm', 'source': 'MCP Registry',
             'fit_status': 'ok', 'fit_reason': 'npm'},
        ]
        with mock.patch('local_ai.page.CatalogThread.start'):
            page = LocalAiPage()
            self.assertFalse(page.b_search_third.isEnabled())
            self.assertEqual(page.catalog_status.text(), '')

            page.third_party.setChecked(True)
            self.assertEqual(page.catalog_status.text(), 'Searching 3rd party sources...')
            self.assertFalse(page.b_search_third.isEnabled())

            page._catalog_ready(mocked, '')
            self.assertTrue(page.b_search_third.isEnabled())
            self.assertIn('Found 2', page.catalog_status.text())
            ranked = sources.sort_with_recommended(page._extra_tools)
            self.assertEqual([t['source'] for t in ranked], ['MCP Registry', 'Flathub'])
            # Built-in Recommended offerings stay above third-party rows in the table sort.
            sources_in_table = [t.get('source') or 'Recommended' for t in page._all_tools]
            rec = [s for s in sources_in_table if s == 'Recommended']
            rest = [s for s in sources_in_table if s != 'Recommended']
            self.assertTrue(rec, 'built-in recommended tools are still listed')
            if rest:
                self.assertEqual(sources_in_table[:len(rec)], ['Recommended'] * len(rec))

            page.third_party.setChecked(False)
            self.assertEqual(page._extra_tools, [])
            self.assertFalse(page.b_search_third.isEnabled())
            self.assertEqual(page.catalog_status.text(), '')
        app.processEvents()


if __name__ == '__main__':
    unittest.main()
