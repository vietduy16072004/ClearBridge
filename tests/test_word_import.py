import tempfile
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

from storage import read_unicode


class WordImportTests(unittest.TestCase):
    def test_bom_and_line_endings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'note.txt'
            for encoding in ['utf-8-sig', 'utf-16', 'utf-32', 'utf-32-be']:
                with self.subTest(encoding=encoding):
                    text = 'Dữ liệu\r\nTiếng Việt'
                    if encoding == 'utf-32-be':
                        text = '\ufeff' + text
                    path.write_bytes(text.encode(encoding))
                    self.assertEqual(read_unicode(path), 'Dữ liệu\nTiếng Việt')

    def test_large_files_are_rejected_with_a_bounded_read(self):
        limit = 10 * 1024 * 1024
        reader = mock_open(read_data=b'x' * (limit + 1))
        with patch.object(Path, 'open', reader), self.assertRaisesRegex(ValueError, '10 MB'):
            read_unicode('large.txt')
        reader().read.assert_called_once_with(limit + 1)
