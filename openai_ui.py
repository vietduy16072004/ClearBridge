"""Settings controls for an optional connection with local Windows storage."""
from PyQt5 import QtCore, QtWidgets as W

from openai_credentials import CredentialStore, CredentialStoreError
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

    def __init__(self, store=None):
        super().__init__('Kết nối OpenAI API')
        self.store = store if store is not None else CredentialStore()
        self.key = ''
        self.saved = False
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
        self.remember = W.QCheckBox('Ghi nhớ API key trên máy này')
        self.remember.setToolTip('Lưu trong Windows Credential Manager. Bỏ chọn để xóa khóa đã lưu.')
        self.remember.toggled.connect(self.remember_changed)
        layout.addWidget(self.remember)
        self.status = W.QLabel('Chưa kết nối. API key chỉ dùng trong lần mở app này.')
        self.status.setObjectName('muted')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        try:
            self.key = self.store.read()
        except CredentialStoreError:
            set_text(self.status, 'Không đọc được API key đã lưu từ Windows Credential Manager.')
        if self.key:
            self.saved = True
            self.set_remember_checked(True)
            self.disconnect_button.setEnabled(True)
            set_text(self.status, 'Đã nạp API key từ Windows Credential Manager.')

    def set_remember_checked(self, checked):
        with QtCore.QSignalBlocker(self.remember):
            self.remember.setChecked(checked)

    def save_key(self):
        try:
            self.store.write(self.key)
        except CredentialStoreError:
            self.set_remember_checked(self.saved)
            set_text(self.status, 'Không lưu được API key vào Windows Credential Manager. Khóa đang dùng vẫn ở trong phiên này.')
        else:
            self.saved = True
            set_text(self.status, 'Đã kết nối và lưu API key trên máy này.')

    def remember_changed(self, checked):
        if checked:
            if self.key:
                self.save_key()
            return
        if self.saved:
            try:
                self.store.delete()
            except CredentialStoreError:
                self.set_remember_checked(True)
                set_text(self.status, 'Chưa xóa được API key đã lưu trong Windows Credential Manager.')
                return
            self.saved = False
            set_text(self.status, 'Đã xóa API key đã lưu. Khóa đang dùng chỉ còn hiệu lực trong phiên này.'
                     if self.key else 'Đã xóa API key đã lưu.')

    def connect_key(self):
        if self.worker or self.closing:
            return
        key = self.input.text().strip()
        if not key:
            set_text(self.status, 'Nhập API key OpenAI hợp lệ.')
            return
        self.input.clear()
        self.input.setEnabled(False)
        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(False)
        self.remember.setEnabled(False)
        set_text(self.status, 'Đang kiểm tra kết nối OpenAI…')
        self.worker = ConnectionCheck(key, self)
        self.worker.finished.connect(self.check_finished)
        self.worker.start()

    def check_finished(self):
        worker, self.worker = self.worker, None
        if not self.closing:
            if worker.error:
                set_text(self.status, worker.error)
            else:
                self.key = worker.key
                if self.remember.isChecked():
                    self.save_key()
                else:
                    set_text(self.status, 'Đã kết nối cho lần mở app này.')
            self.input.setEnabled(True)
            self.connect_button.setEnabled(True)
            self.disconnect_button.setEnabled(bool(self.key))
            self.remember.setEnabled(True)
            self.changed.emit()
        worker.key = ''
        worker.deleteLater()
        self.idle.emit()

    def disconnect(self):
        self.key = ''
        self.input.clear()
        self.disconnect_button.setEnabled(False)
        set_text(self.status, 'Đã ngắt kết nối phiên này. Bỏ chọn Ghi nhớ để xóa API key đã lưu.' if self.saved
                 else 'Chưa kết nối. API key chỉ dùng trong lần mở app này.')
        self.changed.emit()
