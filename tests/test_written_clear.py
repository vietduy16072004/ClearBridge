import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from PyQt5 import QtWidgets as W

import ui_language
from translation_ui import WrittenTranslator


class WrittenClearTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        cls.app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.panel = WrittenTranslator(lambda: '')
        self.addCleanup(self.panel.deleteLater)

    def test_clear_resets_both_fields_and_available_actions(self):
        panel = self.panel
        self.assertFalse(panel.clear_button.isEnabled())
        panel.source.setPlainText('Tôi sẽ kiểm tra.')
        panel.target.setPlainText("I'll check.")
        panel.copy_button.setEnabled(True)
        panel.alternatives_button.setEnabled(True)
        panel.alternatives = ("I'll take a look.",)

        panel.clear_button.click()

        self.assertEqual(panel.source.toPlainText(), '')
        self.assertEqual(panel.target.toPlainText(), '')
        self.assertFalse(panel.timer.isActive())
        self.assertFalse(panel.translate_button.isEnabled())
        self.assertFalse(panel.copy_button.isEnabled())
        self.assertFalse(panel.alternatives_button.isEnabled())
        self.assertFalse(panel.clear_button.isEnabled())
        self.assertEqual(panel.alternatives, ())
        self.assertEqual(panel.message.text(), ui_language.text('{count} / 2.500', count='0'))

    def test_pending_result_cannot_restore_text_after_clear(self):
        panel = self.panel
        text = 'Tôi sẽ kiểm tra.'
        panel.source.setPlainText(text)
        panel.current_request = panel.request()
        panel.worker = SimpleNamespace(model=None, result="I'll check.", deleteLater=Mock())
        panel.clear_button.click()

        panel.source.setPlainText(text)
        panel.on_complete()

        self.assertEqual(panel.target.toPlainText(), '')
        self.assertTrue(panel.timer.isActive())
