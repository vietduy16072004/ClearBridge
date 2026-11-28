"""Offline text translator and hover cards for meeting questions."""
import html

from core import TextTranslator
from meeting_language import protected_names
from PyQt5 import QtCore, QtGui, QtWidgets as W
import ui_language
from ui_language import text as tr, set_text
from openai_text import OpenAIError, translate as translate_openai


class TranslateWorker(QtCore.QThread):
    def __init__(self, text, names, model, parent, cloud_key=''):
        super().__init__(parent)
        self.text, self.names, self.model = text, names, model
        self.result = ''
        self.error = ''
        self.cloud_key = cloud_key
        self.online = bool(cloud_key)

    def run(self):
        try:
            if self.online:
                self.result = translate_openai(self.cloud_key, self.text, self.names)
            else:
                if self.model is None:
                    self.model = TextTranslator('vi-en')
                self.result = self.model.translate(self.text, self.names)
            if not self.result:
                self.error = 'Chưa dịch được nội dung này.'
        except OpenAIError as error:
            self.error = str(error)
        except Exception:
            self.error = 'Chưa dịch được nội dung này.'
        finally:
            self.cloud_key = ''


class WrittenTranslator(W.QFrame):
    idle = QtCore.pyqtSignal()
    MAX_CHARS = 2500

    def __init__(self, names, cloud_key=lambda: ''):
        super().__init__()
        self.names = names
        self.cloud_key = cloud_key
        self.worker = None
        self.model = None
        self.current_request = None
        self.result_online = False
        self.closing = False
        self.showing_count = True
        self.setObjectName('panel')
        self.setMinimumWidth(285)
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(16, 15, 16, 15)
        layout.setSpacing(12)
        heading = W.QLabel('Dịch văn bản')
        heading.setStyleSheet('font-size: 19px; font-weight: 600;')
        layout.addWidget(heading)
        layout.addWidget(W.QLabel('Tiếng Việt'))
        self.source = W.QPlainTextEdit()
        self.source.setPlaceholderText('Nhập hoặc dán câu bạn muốn nói…')
        self.source.setAccessibleName('Văn bản tiếng Việt')
        layout.addWidget(self.source, 1)
        actions = W.QHBoxLayout()
        self.message = W.QLabel('0 / 2.500')
        self.message.setObjectName('muted')
        self.message.setWordWrap(True)
        actions.addWidget(self.message, 1)
        self.translate_button = W.QPushButton('Dịch ngay')
        self.translate_button.setEnabled(False)
        self.translate_button.clicked.connect(self.translate)
        actions.addWidget(self.translate_button)
        layout.addLayout(actions)
        self.api_button = W.QPushButton('Dịch qua OpenAI')
        self.api_button.setToolTip('Gửi văn bản đang nhập đến OpenAI để dịch. Có thể tính phí API.')
        self.api_button.clicked.connect(lambda: self.translate(online=True))
        self.api_button.hide()
        layout.addWidget(self.api_button)
        layout.addWidget(W.QLabel('Tiếng Anh'))
        self.target = W.QPlainTextEdit()
        self.target.setReadOnly(True)
        self.target.setPlaceholderText('Bản dịch tiếng Anh sẽ hiện ở đây.')
        self.target.setAccessibleName('Bản dịch tiếng Anh')
        layout.addWidget(self.target, 1)
        self.copy_button = W.QPushButton('Sao chép tiếng Anh')
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy)
        layout.addWidget(self.copy_button)
        self.timer = QtCore.QTimer(self, singleShot=True, interval=420)
        self.timer.timeout.connect(self.translate)
        self.source.textChanged.connect(self.on_edit)

    def request(self):
        return self.source.toPlainText().strip(), protected_names(self.names())

    def on_edit(self):
        size = len(self.source.toPlainText())
        valid = 0 < size <= self.MAX_CHARS and bool(self.source.toPlainText().strip())
        self.translate_button.setEnabled(valid)
        self.refresh_connection()
        self.copy_button.setEnabled(False)
        self.target.clear()
        self.showing_count = True
        self.refresh_number_locale()
        self.timer.stop()
        if valid:
            self.timer.start()

    def refresh_number_locale(self):
        if not self.showing_count:
            return
        size = len(self.source.toPlainText())
        if size > self.MAX_CHARS:
            set_text(self.message, 'Tối đa 2.500 ký tự mỗi lượt.')
            return
        count = f'{size:,}'
        if ui_language.language == 'vi':
            count = count.replace(',', '.')
        set_text(self.message, '{count} / 2.500', count=count)

    def refresh_connection(self):
        connected = bool(self.cloud_key())
        self.api_button.setVisible(connected)
        self.api_button.setEnabled(connected and self.translate_button.isEnabled() and not self.worker)

    def translate(self, online=False):
        self.timer.stop()
        if self.closing or not self.translate_button.isEnabled() or self.worker:
            return
        text, names = self.request()
        if not online and self.current_request == (text, names) and self.target.toPlainText() and not self.result_online:
            return
        key = self.cloud_key() if online else ''
        if online and not key:
            return
        self.current_request = (text, names)
        self.showing_count = False
        set_text(self.message, 'Đang dịch qua OpenAI…' if online else 'Đang dịch…')
        self.worker = TranslateWorker(text, names, self.model, self, cloud_key=key)
        self.worker.finished.connect(self.on_complete)
        self.refresh_connection()
        self.worker.start()

    def on_complete(self):
        worker, self.worker = self.worker, None
        self.model = worker.model
        if self.closing:
            worker.deleteLater()
            self.idle.emit()
            return
        if self.current_request == self.request():
            self.target.setPlainText(worker.result)
            self.copy_button.setEnabled(bool(worker.result))
            self.result_online = worker.online
            set_text(self.message, worker.error or ('Đã dịch qua OpenAI' if worker.online else 'Đã dịch'))
        elif self.translate_button.isEnabled() and not self.timer.isActive():
            self.translate()
        worker.deleteLater()
        self.refresh_connection()

    def copy(self):
        W.QApplication.clipboard().setText(self.target.toPlainText())
        self.showing_count = False
        set_text(self.message, 'Đã sao chép')


class MeetingHistory(W.QTextBrowser):
    def __init__(self):
        super().__init__()
        self.replies = {}
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(self.open_reply)

    @staticmethod
    def reply_html(options):
        lines = [f'<p><b>{html.escape(tr(label))}</b><br>{html.escape(answer)}</p>' for label, answer in options]
        return '<div style="width:330px"><b>' + tr('Gợi ý trả lời bằng tiếng Anh') + '</b>' + ''.join(lines) + '</div>'

    def viewportEvent(self, event):
        if event.type() == QtCore.QEvent.ToolTip:
            options = self.replies.get(self.anchorAt(event.pos()))
            if options:
                W.QToolTip.showText(event.globalPos(), self.reply_html(options), self.viewport(), QtCore.QRect(), 14000)
                return True
            W.QToolTip.hideText()
        return super().viewportEvent(event)

    def open_reply(self, url):
        options = self.replies.get(url.toString())
        if not options:
            return
        menu = W.QMenu(self)
        menu.setToolTipsVisible(True)
        for label, answer in options:
            action = menu.addAction(tr('Sao chép · {label}', label=tr(label)))
            action.setToolTip(answer)
            action.triggered.connect(lambda checked=False, value=answer: W.QApplication.clipboard().setText(value))
        menu.exec_(QtGui.QCursor.pos())
