"""Where Savesmith keeps its data on each system, on made-up home folders, and the launcher's log.

    python core/tests/test_paths.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

CORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, CORE)
import paths  # noqa: E402

LAUNCHER = os.path.abspath(os.path.join(CORE, '..', 'savesmith.pyw'))


class Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        env = {k: v for k, v in os.environ.items() if k not in ('SAVESMITH_DATA', 'XDG_CONFIG_HOME')}
        env.update(HOME=self.home, USERPROFILE=self.home)
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def path(self, *names):
        return os.path.join(self.home, *names)

    def user_dirs(self, line, folder='.config'):
        os.makedirs(self.path(folder), exist_ok=True)
        with open(self.path(folder, 'user-dirs.dirs'), 'w', encoding='utf-8') as f:
            f.write('# a comment\nXDG_MUSIC_DIR="$HOME/Música"\n%s\n' % line)

    def on(self, platform):
        p = mock.patch.object(sys, 'platform', platform)
        p.start()
        self.addCleanup(p.stop)

    def test_linux_uses_the_desktops_documents_folder(self):
        self.on('linux')
        self.user_dirs('XDG_DOCUMENTS_DIR="$HOME/Documentos"')
        self.assertEqual(paths.data_dir(), self.path('Documentos', 'Savesmith'))

    def test_linux_reads_an_absolute_folder_and_xdg_config_home(self):
        self.on('linux')
        self.user_dirs('XDG_DOCUMENTS_DIR="%s"' % self.path('data', 'docs'), 'conf')
        os.environ['XDG_CONFIG_HOME'] = self.path('conf')
        self.assertEqual(paths.documents(), self.path('data', 'docs'))

    def test_linux_without_a_documents_folder(self):
        self.on('linux')
        self.assertEqual(paths.documents(), self.path('Documents'))
        self.user_dirs('XDG_DOCUMENTS_DIR="$HOME/"')            # how xdg-user-dirs says there is none
        self.assertEqual(paths.documents(), self.path('Documents'))

    def test_windows_stays_in_documents(self):
        self.on('win32')
        self.user_dirs('XDG_DOCUMENTS_DIR="$HOME/Documentos"')
        self.assertEqual(paths.data_dir(), self.path('Documents', 'Savesmith'))

    def test_moves_earlier_folders_once(self):
        self.on('linux')
        self.user_dirs('XDG_DOCUMENTS_DIR="$HOME/Documentos"')
        os.makedirs(self.path('Documents', 'Savesmith', 'downloads'))
        self.assertEqual(paths.data_dir(), self.path('Documentos', 'Savesmith'))
        self.assertTrue(os.path.isdir(self.path('Documentos', 'Savesmith', 'downloads')))
        os.makedirs(self.path('Documentos', 'Forja'))
        self.assertEqual(paths.data_dir(), self.path('Documentos', 'Savesmith'))
        self.assertTrue(os.path.isdir(self.path('Documentos', 'Forja')))

    def test_savesmith_data_wins(self):
        os.environ['SAVESMITH_DATA'] = self.path('elsewhere')
        self.assertEqual(paths.data_dir(), self.path('elsewhere'))

    def test_launcher_writes_its_log(self):
        """--log, as the menu entry runs it: the server's output goes to the log file."""
        os.environ['SAVESMITH_DATA'] = self.path('data')
        code = ('import runpy, sys, types; m = types.ModuleType("webserver"); m.main = lambda: print("started");'
                'sys.modules["webserver"] = m; import urllib.request as u\n'
                'def no(*a, **k): raise OSError\n'
                'u.urlopen = no; sys.argv = [%r, "--log"]; runpy.run_path(%r, run_name="__main__")' % (LAUNCHER, LAUNCHER))
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ''), r.stderr)
        with open(self.path('data', 'logs', 'savesmith.log'), encoding='utf-8') as f:
            self.assertIn('started', f.read())


if __name__ == '__main__':
    unittest.main()
