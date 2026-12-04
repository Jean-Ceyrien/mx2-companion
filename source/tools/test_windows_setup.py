"""Hardware-free checks for the per-user Windows installer."""
from pathlib import Path
import tempfile
import unittest
import zipfile

from mx2_windows_setup import EXE, cleanup_script, extract, others_running, shortcut_script


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.payload = self.root / 'payload.zip'
        with zipfile.ZipFile(self.payload, 'w') as archive:
            archive.writestr(EXE, 'new')
            archive.writestr('_internal/data.txt', 'x')

    def tearDown(self):
        self.temporary.cleanup()

    def test_extract_replaces_previous_install_and_reports_progress(self):
        target = self.root / 'MX2 Companion'
        target.mkdir()
        (target / 'stale.txt').write_text('old')
        seen = []
        extract(self.payload, target, lambda done, total: seen.append((done, total)))
        self.assertEqual((target / EXE).read_text(), 'new')
        self.assertFalse((target / 'stale.txt').exists())
        self.assertEqual(seen[-1], (2, 2))
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ['MX2 Companion', 'payload.zip'])

    def test_incomplete_payload_leaves_install_untouched(self):
        with zipfile.ZipFile(self.payload, 'w') as archive:
            archive.writestr('readme.txt', 'x')
        target = self.root / 'MX2 Companion'
        target.mkdir()
        (target / EXE).write_text('old')
        with self.assertRaisesRegex(RuntimeError, 'incomplete'):
            extract(self.payload, target)
        self.assertEqual((target / EXE).read_text(), 'old')

    def test_only_other_companion_processes_block_uninstall(self):
        own = f'"{EXE}","42","Console","1","90 000 K"\n"explorer.exe","7","Console","1","9 K"'
        self.assertFalse(others_running(own, 42))
        self.assertTrue(others_running(own + '\n"MX2BridgeWorker.exe","43","Console","1","9 K"', 42))
        self.assertTrue(others_running(f'"{EXE}","44","Console","1","9 K"', 42))

    def test_shortcut_paths_are_quoted_for_powershell(self):
        script = shortcut_script(Path("C:/Users/O'Neil/Programs/MX2 Companion"), desktop=False)
        self.assertIn("O''Neil", script)
        self.assertNotIn("GetFolderPath('Desktop')", script)
        self.assertIn("GetFolderPath('Desktop')", shortcut_script(Path('C:/x'), desktop=True))

    def test_cleanup_waits_for_uninstaller_before_deleting(self):
        script = cleanup_script(321, Path("C:/Users/O'Neil/MX2 Companion"))
        self.assertLess(script.index('Wait-Process -Id 321'), script.index('Remove-Item'))
        self.assertIn("O''Neil", script)


if __name__ == '__main__':
    unittest.main()
