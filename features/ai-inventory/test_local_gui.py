import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.name == 'nt', 'The real Tk/Windows GUI check runs on Windows')
class LocalGuiTests(unittest.TestCase):
    def test_default_window_automatically_prepares_a_file_without_account_actions(self):
        from gui_fixture import write_fixture
        from helper import Window
        with tempfile.TemporaryDirectory() as temporary, \
             patch('helper.subprocess.Popen', side_effect=AssertionError('No browser/CLI launch in the hidden test')):
            window = Window(write_fixture(Path(temporary)), reveal=False, open_folder=False)
            try:
                deadline = time.monotonic() + 15
                while window.local_share is None and time.monotonic() < deadline:
                    window.root.update(); time.sleep(0.02)
                self.assertIsNotNone(window.local_share)
                self.assertTrue(window.local_share.primary.is_file())
                self.assertEqual(window.local_share.primary.suffix, '.txt')
                self.assertFalse(window.advanced_visible)
                self.assertEqual(window.advanced.winfo_manager(), '')
                self.assertEqual(str(window.folder_button['state']), 'normal')
                self.assertFalse((Path(temporary) / 'receipt.ok').exists())
            finally: window.root.destroy()
