import os
import unittest

from PyQt5 import QtCore, QtWidgets as W

import ui_language
from translation_ui import MeetingHistory


class ReplyPopupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        cls.app = W.QApplication.instance() or W.QApplication([])

    def test_click_shows_each_answer_and_copies_only_on_request(self):
        options = (
            ('Làm rõ', 'Could you clarify which step you want me to check?'),
            ('Đề xuất xử lý', "I'll review the latest results and share what I find."),
        )
        clipboard = W.QApplication.clipboard()
        for compact in (False, True):
            with self.subTest(floating=compact):
                history = MeetingHistory(compact=compact)
                history.show()
                self.addCleanup(history.close)
                history.replies['clearbridge-reply:1-5'] = options
                clipboard.setText('Previous clipboard text')
                history.anchorClicked.emit(QtCore.QUrl('clearbridge-reply:1-5'))

                popup = history.findChild(W.QDialog, 'replyPopup')
                self.assertIsNotNone(popup)
                self.assertTrue(popup.isVisible())
                self.assertEqual([label.text() for label in popup.findChildren(W.QLabel, 'replyAnswer')],
                                 [answer for _, answer in options])
                self.assertEqual(clipboard.text(), 'Previous clipboard text')
                buttons = popup.findChildren(W.QPushButton, 'copyReply')
                buttons[1].click()
                self.assertEqual(clipboard.text(), options[1][1])
                self.assertEqual(buttons[1].text(), ui_language.text('Đã sao chép'))
                popup.close()
