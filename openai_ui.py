"""Settings controls for an optional, session-only connection."""
from PyQt5 import QtCore, QtWidgets as W

from openai_text import OpenAIError, verify
from ui_language import set_text


class ConnectionCheck(QtCore.QThread):
    def __init__(self, key, parent):
        super().__init__(parent)
        self.key = key
        self.error = ''

    def run(self):
        try:
            verify(self.key)
        except OpenAIError as error:
            self.error = str(error)
        except Exception:
            self.error = 'Không thể xác minh kết nối OpenAI.'


class OpenAIConnection(W.QGroupBox):
    changed = QtCore.pyqtSignal()
    idle = QtCore.pyqtSignal()

    def __init__(self):
        super().__init__('Kết nối OpenAI API')
        self.key = ''
        self.worker = None
        self.closing = False
        layout = W.QVBoxLayout(self)
        note = W.QLabel('Không bắt buộc. Chỉ văn bản bạn chủ động gửi mới được chuyển đến OpenAI và có thể tính phí API.')
        note.setWordWrap(True)
        layout.addWidget(note)
        row = W.QHBoxLayout()
        self.input = W.QLineEdit()
        self.input.setEchoMode(W.QLineEdit.Password)
        self.input.setPlaceholderText('API key OpenAI của bạn')
        self.input.setAccessibleName('API key OpenAI của bạn')
        self.input.setMaxLength(512)
        self.input.returnPressed.connect(self.connect_key)
        row.addWidget(self.input, 1)
        self.connect_button = W.QPushButton('Kiểm tra và kết nối')
        self.connect_button.clicked.connect(self.connect_key)
        row.addWidget(self.connect_button)
        self.disconnect_button = W.QPushButton('Ngắt kết nối')
        self.disconnect_button.clicked.connect(self.disconnect)
        self.disconnect_button.setEnabled(False)
        row.addWidget(self.disconnect_button)
        layout.addLayout(row)
        self.status = W.QLabel('Chưa kết nối. API key chỉ dùng trong lần mở app này.')
        self.status.setObjectName('muted')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

    def connect_key(self):
        if self.worker or self.closing:
            return
        key = self.input.text().strip()
        if not key:
            set_text(self.status, 'Nhập API key OpenAI hợp lệ.')
            return
        self.key = ''
        self.changed.emit()
        self.input.clear()
        self.input.setEnabled(False)
        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(False)
        set_text(self.status, 'Đang kiểm tra kết nối OpenAI…')
        self.worker = ConnectionCheck(key, self)
        self.worker.finished.connect(self.check_finished)
        self.worker.start()

    def check_finished(self):
        worker, self.worker = self.worker, None
        if not self.closing:
            self.key = '' if worker.error else worker.key
            set_text(self.status, worker.error or 'Đã kết nối cho lần mở app này.')
            self.input.setEnabled(True)
            self.connect_button.setEnabled(True)
            self.disconnect_button.setEnabled(bool(self.key))
            self.changed.emit()
        worker.key = ''
        worker.deleteLater()
        self.idle.emit()

    def disconnect(self):
        self.key = ''
        self.input.clear()
        self.disconnect_button.setEnabled(False)
        set_text(self.status, 'Chưa kết nối. API key chỉ dùng trong lần mở app này.')
        self.changed.emit()
