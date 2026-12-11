import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PyQt5 import QtCore, QtGui, QtTest, QtWidgets as W

from app import MainWindow


class SettingsNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        cls.app = W.QApplication.instance() or W.QApplication([])

    def test_existing_list_and_new_lines_are_saved_and_used(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            settings = folder / 'settings.json'
            original = 'Thanh Hà, Mei Chen; Noor Ahmed'
            settings.write_text(json.dumps({'names': original}, ensure_ascii=False), encoding='utf-8')
            with (patch('app.APP_DIR', folder),
                  patch('app.ensure_dirs'),
                  patch('app.MainWindow.refresh_devices'),
                  patch('openai_credentials.CredentialStore.read', return_value='')):
                window = MainWindow()
                try:
                    window.settings_window.show()
                    self.app.processEvents()
                    editor = window.names
                    self.assertIsInstance(editor, W.QPlainTextEdit)
                    self.assertEqual(editor.toPlainText(), original)
                    self.assertEqual(editor.width(), window.hints.width())
                    self.assertGreater(editor.geometry().top(), window.hints.geometry().bottom())
                    self.assertEqual(editor.lineWrapMode(), W.QPlainTextEdit.WidgetWidth)
                    editor.moveCursor(QtGui.QTextCursor.End)
                    QtTest.QTest.keyClick(editor, QtCore.Qt.Key_Return)
                    editor.insertPlainText('Bảo Anh')
                    self.assertIn('Bảo Anh', window.written.request()[1])
                    self.assertIn('Mei Chen', window.written.request()[1])
                    window.settings_window.close()
                    persisted = json.loads(settings.read_text(encoding='utf-8'))
                    self.assertEqual(persisted['names'], original + '\nBảo Anh')
                finally:
                    window.close()
