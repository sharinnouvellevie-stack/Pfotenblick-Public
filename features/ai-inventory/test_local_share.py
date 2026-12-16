import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from PIL import Image
from catalogue import INDEX, CatalogueError
from local_share import MAX_DIRECT_TEXT_BYTES, explorer_command, prepare_local_share
from test_catalogue import fixture, write_export, O


class LocalShareTests(unittest.TestCase):
    def test_small_list_is_direct_text_without_login_upload_or_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            export = write_export(root, fixture())
            original = export.read_bytes()
            (root / 'unselected-secret.txt').write_text('must never be included')
            with patch('socket.create_connection', side_effect=AssertionError('No network allowed')):
                result = prepare_local_share(export, now='2026-12-02T18:00:00Z')
            self.assertEqual(result.primary.suffix, '.txt')
            text = result.primary.read_text(encoding='utf-8')
            self.assertIn('Rote Jacke & Größe M', text)
            self.assertIn('$(evil)', text)
            self.assertIn('Keine Outfitbilder ausgewählt.', text)
            self.assertNotIn(str(root), text)
            self.assertNotIn('must never be included', text)
            self.assertFalse((root / 'receipt.ok').exists())
            metadata = json.loads((result.directory / 'freigabe.json').read_text(encoding='utf-8'))
            self.assertFalse(metadata['uploaded']); self.assertFalse(metadata['requires_github'])
            self.assertEqual(metadata['sha256'], hashlib.sha256(result.primary.read_bytes()).hexdigest())
            self.assertEqual(export.read_bytes(), original)

    def test_six_thousand_entries_remain_in_one_plain_text_attachment(self):
        import uuid
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); data = fixture(); data['outfits'] = []
            data['items'] = [{'id': str(uuid.UUID(int=i+1)), 'name': f'LaraX Kleidung {i}',
                              'folder': 'Kleidung / Meine Outfits / Alltag', 'kind': 'clothing'} for i in range(6024)]
            result = prepare_local_share(write_export(root, data))
            self.assertEqual(result.primary.suffix, '.txt')
            self.assertLess(result.primary.stat().st_size, MAX_DIRECT_TEXT_BYTES)
            lines = result.primary.read_text(encoding='utf-8').splitlines()
            rows = [json.loads(line) for line in lines if line.startswith('["')]
            self.assertEqual(len(rows), 6024)
            self.assertEqual({row[2] for row in rows}, {row['name'] for row in data['items']})

    def test_selected_photos_are_a_single_zip_with_no_unselected_files_or_local_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); (root / 'images').mkdir()
            Image.new('RGB', (1600, 800), 'red').save(root / f'images/{O}.png')
            Image.new('RGB', (10, 10), 'blue').save(root / 'images/unselected.png')
            data = fixture(); data['images'] = [{'outfit_id': O, 'file': f'images/{O}.png'}]
            result = prepare_local_share(write_export(root, data))
            self.assertEqual(result.primary.suffix, '.zip')
            with zipfile.ZipFile(result.primary) as archive:
                names = archive.namelist()
                photos = [n for n in names if n.endswith('.png')]
                self.assertEqual(photos, [f'export/bilder/{O}.png'])
                self.assertFalse(any('unselected' in n or '..' in n for n in names))
                index = json.loads(archive.read(INDEX)); self.assertEqual(index['counts']['selected_images'], 1)
                self.assertEqual(index['delivery'], 'user-attached file; no automatic upload')
                self.assertNotIn(str(root), archive.read(INDEX).decode())
                import io
                image = Image.open(io.BytesIO(archive.read(photos[0])))
                self.assertEqual(image.size, (512, 256)); self.assertFalse(image.getexif())
            self.assertTrue((result.individual_files / photos[0]).is_file())

    def test_large_text_uses_paged_zip(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = fixture()
            data['items'][0]['folder'] = 'Langer Ordner ' * 500
            data['items'][1]['folder'] = 'Anderer Ordner ' * 500
            export = write_export(root, data)
            with patch('local_share.MAX_DIRECT_TEXT_BYTES', 300):
                result = prepare_local_share(export)
            self.assertEqual(result.primary.suffix, '.zip')
            with zipfile.ZipFile(result.primary) as archive:
                self.assertIn(INDEX, archive.namelist())
                self.assertNotIn('Pfotenblick-Kleiderschrank.txt', archive.namelist())

    def test_cancellation_and_write_failure_leave_no_partial_share(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); export = write_export(root, fixture())
            with self.assertRaises(CatalogueError): prepare_local_share(export, cancelled=lambda: True)
            with patch('local_share.os.replace', side_effect=OSError('not writable')):
                with self.assertRaises(OSError): prepare_local_share(export)
            self.assertFalse(list(root.glob('.pfotenblick-chat-*')))
            self.assertFalse(list(root.glob('fuer-chatgpt-*')))
            self.assertTrue(export.is_file())

    def test_repeated_preparation_is_separate_and_shell_command_keeps_path_one_argument(self):
        with tempfile.TemporaryDirectory(prefix='Pfotenblick spaces ') as temporary:
            root = Path(temporary); export = write_export(root, fixture())
            first = prepare_local_share(export); before = first.primary.read_bytes()
            second = prepare_local_share(export)
            self.assertNotEqual(first.directory, second.directory)
            self.assertEqual(first.primary.read_bytes(), before)
            self.assertEqual(explorer_command(second.primary), ['explorer.exe', '/select,', str(second.primary.resolve())])


if __name__ == '__main__': unittest.main()
