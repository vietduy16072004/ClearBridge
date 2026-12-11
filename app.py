from __future__ import annotations

import collections
import ctypes
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path
from ctypes import wintypes
sys.dont_write_bytecode = True

from paths import HOME_DIR, CONFIG_DIR, LOG_DIR, EXPORT_DIR, TEMP_DIR, ensure_dirs
from core import AudioBuffer, Caption, LocalModels, Loopback, Pipeline, devices, ROOT
from PyQt5 import QtCore, QtGui, QtWidgets as W
from storage import export_transcript, convert_to_word
from drafts import DraftSession
from translation_ui import MeetingHistory, WrittenTranslator
import ui_language
from ui_language import text as tr, set_text
from version import VERSION
from openai_ui import OpenAIConnection

APP_DIR = CONFIG_DIR
APP_ID = 'ClearBridge.Desktop'


def notice(level, parent, title, detail):
    getattr(W.QMessageBox, level)(parent, tr(title), ui_language.message(detail))


def confirm(parent, title, detail):
    box = W.QMessageBox(W.QMessageBox.Question, tr(title), tr(detail),
                        W.QMessageBox.Yes | W.QMessageBox.No, parent)
    box.button(W.QMessageBox.Yes).setText('Yes' if ui_language.language == 'en' else 'Có')
    box.button(W.QMessageBox.No).setText('No' if ui_language.language == 'en' else 'Không')
    box.setDefaultButton(W.QMessageBox.No)
    return box.exec_() == W.QMessageBox.Yes


def gear_icon():
    """Draw a settings gear independently of Windows font glyphs."""
    canvas = QtGui.QPixmap(48, 48)
    canvas.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(canvas)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    painter.scale(2, 2)
    painter.setPen(QtGui.QPen(QtGui.QColor('#203347'), 1.65, QtCore.Qt.SolidLine,
                             QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))
    outline = QtGui.QPainterPath()
    profile = ((-15, 7.3), (-9, 9.8), (9, 9.8), (15, 7.3))
    for tooth in range(8):
        for index, (offset, radius) in enumerate(profile):
            angle = math.radians(tooth * 45 + offset - 90)
            point = QtCore.QPointF(12 + radius * math.cos(angle), 12 + radius * math.sin(angle))
            if tooth == index == 0:
                outline.moveTo(point)
            else:
                outline.lineTo(point)
    outline.closeSubpath()
    painter.drawPath(outline)
    painter.drawEllipse(QtCore.QPointF(12, 12), 3.15, 3.15)
    painter.end()
    return QtGui.QIcon(canvas)


def pin_icon():
    canvas = QtGui.QPixmap(48, 48)
    canvas.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(canvas)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    painter.scale(2, 2)
    painter.translate(12, 11)
    painter.rotate(35)
    painter.translate(-12, -11)
    painter.setPen(QtGui.QPen(QtGui.QColor('#203347'), 1.6, QtCore.Qt.SolidLine,
                             QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))
    outline = QtGui.QPainterPath(QtCore.QPointF(8, 3))
    for x, y in ((16, 3), (16, 5), (14.5, 6), (14.5, 10.5), (18, 14), (18, 16),
                 (6, 16), (6, 14), (9.5, 10.5), (9.5, 6), (8, 5)):
        outline.lineTo(x, y)
    outline.closeSubpath()
    painter.drawPath(outline)
    painter.drawLine(12, 16, 12, 21)
    painter.end()
    return QtGui.QIcon(canvas)


def set_windows_topmost(window, enabled):
    """Change z-order in place so pinning preserves focus, size and position."""
    set_position = ctypes.windll.user32.SetWindowPos
    set_position.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                             ctypes.c_int, ctypes.c_int, wintypes.UINT]
    set_position.restype = wintypes.BOOL
    topmost, not_topmost = -1, -2
    no_size, no_move, no_activate = 0x0001, 0x0002, 0x0010
    return bool(set_position(int(window.winId()), topmost if enabled else not_topmost,
                             0, 0, 0, 0, no_size | no_move | no_activate))

STYLE = '''
QWidget { background: #f5f7fb; color: #203347; font-family: "Segoe UI"; font-size: 14px; }
QLabel#brand { font-size: 29px; font-weight: 700; }
QLabel { background: transparent; }
QLabel#muted { color: #75869a; }
QLabel#pill { color: #168368; background: #e1f5ec; border-radius: 12px; padding: 6px 12px; }
QFrame#panel { background: #ffffff; border: 1px solid #e0e7ef; border-radius: 14px; }
QComboBox, QLineEdit, QSpinBox { background: #f8fafc; border: 1px solid #dbe3ed; border-radius: 7px; padding: 8px; selection-background-color: #b5eadc; selection-color: #203347; }
QPlainTextEdit { background: #f8fafc; border: 1px solid #dbe3ed; border-radius: 8px; padding: 8px; }
QPlainTextEdit:focus { border-color: #159d83; }
QSplitter::handle:horizontal { background: #dbe4ed; margin: 12px 6px; border-radius: 1px; }
QSplitter::handle:horizontal:hover { background: #8cbdb3; }
QComboBox:focus, QLineEdit:focus { border: 1px solid #159d83; }
QComboBox::drop-down { border: 0; width: 24px; }
QPushButton { background: #ffffff; border: 1px solid #dbe3ed; border-radius: 8px; padding: 10px 16px; }
QPushButton:hover { background: #edf7f4; border-color: #a5d9ca; }
QPushButton#pin:checked { background: #d8f2ea; border-color: #66b9a7; }
QPushButton#floatingCaptions:checked { background: #d8f2ea; border-color: #66b9a7; }
QPushButton#captionNav { padding: 3px 11px; font-size: 18px; font-weight: 600; }
QPushButton#clearWritten { padding: 0; min-height: 36px; font-size: 20px; font-weight: 600; }
QPushButton:disabled { color: #9daab7; background: #f0f3f7; border-color: #e4e9ef; }
QPushButton#primary { background: #139c82; color: #ffffff; border: 0; font-weight: 700; }
QPushButton#primary:hover { background: #0b8871; }
QPushButton#primary:disabled { background: #cae6df; color: #80aaa0; }
QTextBrowser { background: #ffffff; border: 1px solid #e0e7ef; border-radius: 12px; padding: 14px; selection-background-color: #c6eee3; }
QDialog#replyPopup { background: #ffffff; border: 1px solid #b8d9d0; }
QLabel#replyTitle { font-size: 16px; font-weight: 600; }
QFrame#replyCard { background: #f2f8f6; border: 1px solid #dcebe5; border-radius: 8px; }
QLabel#replyCategory { color: #366959; font-size: 12px; font-weight: 600; }
QLabel#replyAnswer { font-size: 16px; }
QPushButton#replyClose { padding: 0; min-width: 30px; min-height: 29px; font-size: 20px; }
QPushButton#copyReply { padding: 5px 10px; }
QProgressBar { background: #e4ebeF; border: 0; border-radius: 3px; max-height: 5px; }
QProgressBar::chunk { background: #25b397; border-radius: 3px; }
QCheckBox { spacing: 7px; background: transparent; }
QToolTip { background: #ffffff; color: #203347; border: 1px solid #b2d5c9; padding: 6px; }
QScrollBar:vertical { background: #f5f7fb; width: 10px; margin: 4px; }
QScrollBar::handle:vertical { background: #cfdae4; min-height: 24px; border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
'''


class Worker(QtCore.QThread):
    status = QtCore.pyqtSignal(str)
    error = QtCore.pyqtSignal(str)
    caption = QtCore.pyqtSignal(object)
    level = QtCore.pyqtSignal(float)
    ready = QtCore.pyqtSignal()

    def __init__(self, index, hints, quiet, fast, models=None, names=''):
        super().__init__()
        self.index, self.hints, self.quiet, self.fast = index, hints, quiet, fast
        self.names = names
        self.models = models
        self.sink = AudioBuffer(max_seconds=10)
        self.capture = self.pipeline = None
        self.cancelled = False
        self.last_meter = 0

    def meter(self, value):
        if time.monotonic() - self.last_meter > .1:
            self.level.emit(value)
            self.last_meter = time.monotonic()

    def run(self):
        try:
            quality = 'fast' if self.fast else 'accurate'
            if self.models is None or self.models.quality != quality:
                self.models = LocalModels(self.status.emit, quality=quality)
            if self.cancelled:
                return
            self.pipeline = Pipeline(self.models, self.sink, self.caption.emit, self.status.emit,
                                     hints=self.hints, quiet=self.quiet, fast=self.fast, names=self.names)
            self.capture = Loopback(self.index, self.sink, self.meter, self.capture_error)
            if self.cancelled:
                return
            self.capture.start()
            self.ready.emit()
            self.pipeline.run()
        except Exception as e:
            self.error.emit(str(e))
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            # Traceback contains diagnostics, never audio/transcript.
            (LOG_DIR / 'error.log').write_text(traceback.format_exc(), encoding='utf-8')
        finally:
            if self.capture:
                self.capture.stop()
            self.sink.close()

    def capture_error(self, message):
        if 'tràn bộ đệm' in message:
            self.status.emit(message)
            return
        self.error.emit(message)
        self.sink.close()

    def stop(self):
        self.cancelled = True
        if self.capture:
            self.capture.stop_event.set()
        if self.pipeline:
            self.pipeline.stop()
        self.sink.close()


class SubtitleWindow(W.QWidget):
    dismissed = QtCore.pyqtSignal()

    def __init__(self):
        super().__init__(None, QtCore.Qt.Window | QtCore.Qt.WindowStaysOnTopHint)
        self.setWindowTitle('ClearBridge · Phụ đề nổi')
        self.setWindowIcon(W.QApplication.windowIcon())
        self.resize(900, 435)
        self.setMinimumSize(450, 250)
        lay = W.QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 16)
        header = W.QHBoxLayout()
        title = W.QLabel('Phụ đề cuộc họp')
        title.setStyleSheet('font-size: 18px; font-weight: 600;')
        header.addWidget(title)
        header.addStretch()
        self.history = MeetingHistory(compact=True)
        header.addLayout(self.history.navigation())
        lay.addLayout(header)
        lay.addWidget(self.history, 1)

    def closeEvent(self, event):
        super().closeEvent(event)
        self.dismissed.emit()


class ExportDialog(W.QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Lưu bản dịch')
        self.setMinimumWidth(440)
        lay = W.QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(14)
        lay.addWidget(W.QLabel('Định dạng file'))
        self.format = W.QComboBox()
        self.format.addItem('Văn bản · TXT · UTF-8', '.txt')
        self.format.addItem('Markdown · MD · UTF-8', '.md')
        self.format.addItem('Microsoft Word · DOCX', '.docx')
        lay.addWidget(self.format)
        self.english = W.QCheckBox('Lưu kèm câu tiếng Anh để đối chiếu')
        self.timestamps = W.QCheckBox('Kèm mốc thời gian')
        self.timestamps.setChecked(True)
        lay.addWidget(self.english)
        lay.addWidget(self.timestamps)
        info = W.QLabel('Mặc định chỉ lưu bản dịch tiếng Việt.\nFile giữ nguyên dấu và có thể mở lại sau cuộc họp.')
        info.setObjectName('muted')
        info.setWordWrap(True)
        lay.addWidget(info)
        actions = W.QHBoxLayout()
        cancel = W.QPushButton('Hủy')
        cancel.clicked.connect(self.reject)
        save = W.QPushButton('Chọn nơi lưu…')
        save.setObjectName('primary')
        save.clicked.connect(self.accept)
        actions.addWidget(cancel)
        actions.addStretch()
        actions.addWidget(save)
        lay.addLayout(actions)
        ui_language.refresh(self)


class DraftDecisionDialog(W.QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Tạo bản tạm khi dừng?')
        self.setMinimumWidth(490)
        lay = W.QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(16)
        title = W.QLabel('Giữ bản tạm của phiên vừa kết thúc?')
        title.setStyleSheet('font-size: 19px; font-weight: 600;')
        lay.addWidget(title)
        info = W.QLabel('Giữ bản tạm để lưu phụ đề đã chốt từ đầu phiên. Nếu không giữ, file tự lưu sẽ chuyển vào Thùng rác Windows. Các bản lưu thủ công vẫn được giữ.')
        info.setWordWrap(True)
        info.setObjectName('muted')
        lay.addWidget(info)
        row = W.QHBoxLayout()
        self.discard_button = W.QPushButton('Không giữ · Thùng rác')
        self.discard_button.clicked.connect(self.reject)
        self.discard_button.setDefault(True)
        row.addWidget(self.discard_button)
        row.addStretch()
        keep = W.QPushButton('Giữ bản tạm')
        keep.clicked.connect(self.accept)
        keep.setAutoDefault(False)
        keep.setObjectName('primary')
        row.addWidget(keep)
        lay.addLayout(row)
        ui_language.refresh(self)


class MainWindow(W.QMainWindow):
    def __init__(self):
        super().__init__()
        ensure_dirs()
        self.setWindowTitle('ClearBridge · Dịch cuộc họp offline')
        self.setWindowIcon(W.QApplication.windowIcon())
        self.resize(1320, 850)
        self.setMinimumSize(760, 590)
        self.worker = None
        self.models = None
        self.rows = collections.OrderedDict()
        self.session = 0
        self.subtitle = SubtitleWindow()
        self.started_at = 0
        self.pending_close = False
        self.has_error = False
        self.draft_session = None
        self.next_draft_save = 0
        self.settings = self.read_settings()
        ui_language.language = self.settings.get('ui_language', 'vi')
        if ui_language.language not in ('vi', 'en'):
            ui_language.language = 'vi'
        self.build_ui()
        self.refresh_language()
        self.refresh_devices()
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)

    def read_settings(self):
        try:
            return json.loads((APP_DIR / 'settings.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def save_settings(self):
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            data = {'hints': self.hints.text(), 'names': self.names.toPlainText(), 'quiet': self.quiet.isChecked(),
                    'mode': self.mode.currentIndex(), 'device': self.device.currentText(),
                    'draft_minutes': self.draft_minutes.value(), 'ui_language': ui_language.language,
                    'written_visible': self.toggle_text.isChecked(), 'always_on_top': self.pin.isChecked()}
            (APP_DIR / 'settings.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        except OSError:
            pass

    def build_ui(self):
        root = W.QWidget()
        self.setCentralWidget(root)
        lay = W.QVBoxLayout(root)
        root_layout = lay
        lay.setContentsMargins(28, 24, 28, 22)
        lay.setSpacing(16)
        top = W.QHBoxLayout()
        brand = W.QLabel('ClearBridge')
        brand.setObjectName('brand')
        top.addWidget(brand)
        gear = W.QPushButton()
        gear.setIcon(gear_icon())
        gear.setIconSize(QtCore.QSize(20, 20))
        gear.setFixedSize(40, 38)
        gear.setAccessibleName('Cài đặt')
        gear.setToolTip('Cài đặt')
        gear.clicked.connect(self.open_settings)
        top.addWidget(gear)
        self.pin = W.QPushButton()
        self.pin.setObjectName('pin')
        self.pin.setIcon(pin_icon())
        self.pin.setIconSize(QtCore.QSize(20, 20))
        self.pin.setFixedSize(40, 38)
        self.pin.setCheckable(True)
        self.pin.setChecked(bool(self.settings.get('always_on_top', False)))
        self.pin.toggled.connect(self.toggle_pin)
        top.addWidget(self.pin)
        sub = W.QLabel('TIẾNG ANH  →  TIẾNG VIỆT')
        sub.setObjectName('muted')
        top.addWidget(sub)
        self.direction_label = sub
        top.addStretch()
        self.toggle_text = W.QPushButton()
        self.toggle_text.setCheckable(True)
        self.toggle_text.setChecked(self.settings.get('written_visible', True))
        set_text(self.toggle_text, 'Ẩn khung dịch' if self.toggle_text.isChecked() else 'Hiện khung dịch')
        self.toggle_text.toggled.connect(self.toggle_written)
        top.addWidget(self.toggle_text)
        self.overlay = W.QPushButton('Phụ đề nổi')
        self.overlay.setObjectName('floatingCaptions')
        self.overlay.setCheckable(True)
        self.overlay.setToolTip('Mở cửa sổ phụ đề nổi')
        self.overlay.toggled.connect(self.toggle_overlay)
        self.subtitle.dismissed.connect(lambda: self.overlay.setChecked(False))
        top.addWidget(self.overlay)
        pill = W.QLabel('●  Hoàn toàn offline')
        pill.setObjectName('pill')
        top.addWidget(pill)
        lay.addLayout(top)
        split = W.QSplitter(QtCore.Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(14)
        lay.addWidget(split, 1)
        meeting = W.QWidget()
        meeting.setMinimumWidth(310)
        split.addWidget(meeting)
        self.written = WrittenTranslator(lambda: self.names.toPlainText(), lambda: self.api_connection.key)
        self.written.idle.connect(self.close_after_translation)
        split.addWidget(self.written)
        self.written.setVisible(self.toggle_text.isChecked())
        split.setSizes([890, 340])
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        lay = W.QVBoxLayout(meeting)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        self.build_settings()

        controls = W.QHBoxLayout()
        self.start = W.QPushButton('▶  Bắt đầu dịch')
        self.start.setObjectName('primary')
        self.start.clicked.connect(self.start_session)
        controls.addWidget(self.start)
        self.stop = W.QPushButton('■  Dừng')
        self.stop.setEnabled(False)
        self.stop.clicked.connect(self.stop_session)
        controls.addWidget(self.stop)
        self.status = W.QLabel('Sẵn sàng · không dùng micro và không lưu âm thanh')
        self.status.setWordWrap(True)
        controls.addWidget(self.status, 1)
        self.clock = W.QLabel('00:00')
        self.clock.setObjectName('muted')
        controls.addWidget(self.clock)
        root_layout.insertLayout(1, controls)
        self.meter = W.QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setTextVisible(False)
        root_layout.insertWidget(2, self.meter)

        title = W.QHBoxLayout()
        title.addWidget(W.QLabel('NỘI DUNG CUỘC HỌP'))
        title.addStretch()
        self.metrics = W.QLabel('Dữ liệu chỉ ở trên máy')
        self.metrics.setWordWrap(True)
        self.metrics.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.metrics.setObjectName('muted')
        self.metrics.setToolTip('Thời gian xử lý không bao gồm thời gian chờ đủ lời nói. Tuổi âm thanh là thời gian từ mẫu cuối đến lúc có phụ đề.')
        title.addWidget(self.metrics)
        self.history = MeetingHistory()
        title.addLayout(self.history.navigation())
        lay.addLayout(title)
        lay.addWidget(self.history, 1)
        footer = W.QHBoxLayout()
        note = W.QLabel('Bấm Gợi ý trả lời để đọc câu tiếng Anh.')
        note.setObjectName('muted')
        note.setWordWrap(True)
        footer.addWidget(note, 1)
        self.clear = W.QPushButton('Xóa nội dung')
        self.clear.clicked.connect(self.clear_history)
        footer.addWidget(self.clear)
        convert = W.QPushButton('Chuyển sang Word')
        convert.setToolTip('Chọn file TXT hoặc MD đã lưu để tạo file Word, giữ nguyên file gốc.')
        convert.clicked.connect(self.convert_file)
        footer.addWidget(convert)
        self.export = W.QPushButton('Lưu bản dịch')
        self.export.clicked.connect(self.export_history)
        footer.addWidget(self.export)
        root_layout.addLayout(footer)
        data_row = W.QHBoxLayout()
        location = W.QLabel()
        set_text(location, 'Dữ liệu: {path}', path=HOME_DIR)
        location.setObjectName('muted')
        data_row.addWidget(location, 1)
        self.draft_button = W.QPushButton('Tạo bản tạm')
        self.draft_button.clicked.connect(self.create_draft)
        data_row.addWidget(self.draft_button)
        open_data = W.QPushButton('Mở thư mục dữ liệu')
        open_data.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(HOME_DIR))))
        data_row.addWidget(open_data)
        root_layout.addLayout(data_row)
        self.direction_label.setVisible(self.width() >= 1080)
        self.render()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'direction_label'):
            self.direction_label.setVisible(event.size().width() >= 1080)

    def showEvent(self, event):
        super().showEvent(event)
        if self.pin.isChecked():
            self.toggle_pin(True)

    def refresh_pin_hint(self):
        label = tr('Bỏ ghim cửa sổ' if self.pin.isChecked() else 'Ghim cửa sổ lên trên cùng')
        self.pin.setToolTip(label)
        self.pin.setAccessibleName(label)

    def toggle_pin(self, enabled):
        if not set_windows_topmost(self, enabled):
            blocker = QtCore.QSignalBlocker(self.pin)
            self.pin.setChecked(not enabled)
            del blocker
            set_text(self.status, 'Không đổi được trạng thái ghim cửa sổ.')
        else:
            self.save_settings()
        self.refresh_pin_hint()

    def build_settings(self):
        self.settings_window = W.QDialog(self, QtCore.Qt.Window | QtCore.Qt.WindowCloseButtonHint)
        self.settings_window.setWindowTitle('ClearBridge · Cài đặt')
        self.settings_window.setMinimumWidth(705)
        layout = W.QVBoxLayout(self.settings_window)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(16)
        scroll = W.QScrollArea()
        scroll.setFrameShape(W.QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        content = W.QWidget()
        content_layout = W.QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(16)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        heading = W.QLabel('Cài đặt')
        heading.setStyleSheet('font-size: 23px; font-weight: 700;')
        content_layout.addWidget(heading)
        panel = W.QFrame()
        panel.setObjectName('panel')
        grid = W.QGridLayout(panel)
        grid.setContentsMargins(18, 16, 18, 16)
        grid.addWidget(W.QLabel('Thiết bị đang phát âm thanh cuộc họp'), 0, 0, 1, 2)
        grid.addWidget(W.QLabel('Chế độ xử lý'), 0, 2)
        self.device = W.QComboBox()
        self.device.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.device.setMinimumContentsLength(14)
        self.device.setAccessibleName('Thiết bị âm thanh cuộc họp')
        grid.addWidget(self.device, 1, 0)
        self.refresh = W.QPushButton('Làm mới')
        self.refresh.setFixedWidth(100)
        self.refresh.clicked.connect(self.refresh_devices)
        grid.addWidget(self.refresh, 1, 1)
        self.mode = W.QComboBox()
        self.mode.addItems(['Nhanh · phụ đề liên tục', 'Kỹ hơn · dịch khi ngắt câu'])
        self.mode.setCurrentIndex(int(self.settings.get('mode', 0)))
        grid.addWidget(self.mode, 1, 2)
        grid.addWidget(W.QLabel('Từ vựng gợi ý'), 2, 0, 1, 3)
        self.hints = W.QLineEdit(self.settings.get('hints', ''))
        self.hints.setMaxLength(500)
        self.hints.setPlaceholderText('Ví dụ: Project Atlas, invoice, deployment, API')
        self.hints.setToolTip('Gợi ý thuật ngữ, tên sản phẩm và từ viết tắt cho nhận dạng giọng nói.')
        grid.addWidget(self.hints, 3, 0, 1, 3)
        names_label = W.QLabel('Tên riêng cần giữ')
        self.names = W.QPlainTextEdit(self.settings.get('names', ''))
        self.names.setAccessibleName('Tên riêng cần giữ')
        self.names.setMinimumHeight(94)
        self.names.setTabChangesFocus(True)
        self.names.setLineWrapMode(W.QPlainTextEdit.WidgetWidth)
        self.names.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.names.setPlaceholderText('Linh, Minh, Alex')
        self.names.setToolTip('Ngăn cách các tên bằng dấu phẩy hoặc xuống dòng.')
        names_label.setBuddy(self.names)
        grid.addWidget(names_label, 4, 0, 1, 3)
        self.names.textChanged.connect(self.written.on_edit)
        grid.addWidget(self.names, 5, 0, 1, 3)
        self.quiet = W.QCheckBox('Tăng độ nhạy với giọng nhỏ')
        self.quiet.setChecked(self.settings.get('quiet', True))
        self.quiet.setToolTip('Tăng âm có giới hạn và giảm ngưỡng phát hiện giọng nói. Có thể nhạy hơn với tiếng nền.')
        grid.addWidget(self.quiet, 6, 0, 1, 3)
        autosave = W.QHBoxLayout()
        autosave_label = W.QLabel('Tự lưu bản tạm mỗi')
        self.draft_minutes = W.QSpinBox()
        self.draft_minutes.setRange(1, 60)
        self.draft_minutes.setSuffix(' phút')
        self.draft_minutes.setValue(self.settings.get('draft_minutes', 5))
        self.draft_minutes.setAccessibleName('Khoảng thời gian tự lưu bản tạm')
        autosave_label.setBuddy(self.draft_minutes)
        autosave.addWidget(autosave_label)
        autosave.addWidget(self.draft_minutes)
        self.draft_feedback = W.QLabel('')
        self.draft_feedback.setObjectName('muted')
        autosave.addWidget(self.draft_feedback, 1)
        grid.addLayout(autosave, 7, 0, 1, 3)
        grid.setRowStretch(5, 1)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 0)
        grid.setColumnStretch(2, 2)

        interface = W.QHBoxLayout()
        language_label = W.QLabel('Ngôn ngữ giao diện')
        self.interface_language = W.QComboBox()
        self.interface_language.addItem('Tiếng Việt', 'vi')
        self.interface_language.addItem('English', 'en')
        # Language names are displayed in their own languages.
        self.interface_language._combo_ui_copy = []
        self.interface_language.setCurrentIndex(max(0, self.interface_language.findData(ui_language.language)))
        self.interface_language.currentIndexChanged.connect(self.change_language)
        language_label.setBuddy(self.interface_language)
        interface.addWidget(language_label)
        interface.addWidget(self.interface_language)
        interface.addStretch()
        content_layout.addLayout(interface)
        content_layout.addWidget(panel, 1)
        self.api_connection = OpenAIConnection()
        self.api_connection.changed.connect(self.written.refresh_connection)
        self.api_connection.idle.connect(self.close_after_connection)
        self.written.refresh_connection()
        content_layout.addWidget(self.api_connection)
        close = W.QPushButton('Đóng')
        close.setObjectName('primary')
        close.clicked.connect(self.settings_window.close)
        layout.addWidget(close, alignment=QtCore.Qt.AlignRight)
        screen_height = self.screen().availableGeometry().height()
        self.settings_window.resize(705, min(780, screen_height - 36))
        self.settings_window.finished.connect(lambda _: self.save_settings())

    def open_settings(self):
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def change_language(self):
        ui_language.language = self.interface_language.currentData()
        self.refresh_language()
        self.save_settings()

    def refresh_language(self):
        ui_language.refresh(self)
        ui_language.refresh(self.subtitle)
        self.refresh_pin_hint()
        self.written.refresh_number_locale()
        self.render()

    def toggle_written(self, visible):
        self.written.setVisible(visible)
        ui_language.set_text(self.toggle_text, 'Ẩn khung dịch' if visible else 'Hiện khung dịch')
        self.save_settings()

    def refresh_devices(self):
        selected = self.device.currentText() or self.settings.get('device')
        self.device.clear()
        try:
            available, default = devices()
            for d in available:
                self.device.addItem(d['name'].replace(' [Loopback]', ''), int(d['index']))
                if d['index'] == default:
                    self.device.setCurrentIndex(self.device.count()-1)
            if selected:
                i = self.device.findText(selected)
                if i >= 0:
                    self.device.setCurrentIndex(i)
            self.start.setEnabled(bool(available))
            if not available:
                set_text(self.status, 'Chưa thấy thiết bị phát. Kết nối loa/tai nghe rồi bấm Làm mới.')
        except Exception as e:
            set_text(self.status, 'Không đọc được thiết bị: {error}', error=e)
            self.start.setEnabled(False)

    def start_session(self):
        if self.worker and self.worker.isRunning():
            return
        if self.draft_session and not self.finish_draft():
            return
        try:
            self.draft_session = DraftSession()
        except OSError as e:
            notice('warning', self, 'Không mở được thư mục dữ liệu', str(e))
            return
        self.save_settings()
        self.session += 1
        self.has_error = False
        self.started_at = time.monotonic()
        self.next_draft_save = self.started_at + self.draft_minutes.value() * 60
        set_text(self.draft_feedback, '')
        self.worker = Worker(self.device.currentData(), self.hints.text(),
                             self.quiet.isChecked(), self.mode.currentIndex() == 0, self.models,
                             self.names.toPlainText())
        self.worker.status.connect(self.show_status)
        self.worker.error.connect(self.show_error)
        self.worker.caption.connect(self.on_caption)
        self.worker.level.connect(self.on_level)
        self.worker.ready.connect(lambda: set_text(self.status, 'Đang nghe âm thanh cuộc họp…'))
        self.worker.finished.connect(self.session_finished)
        self.set_running(True)
        set_text(self.status, 'Đang khởi động mô hình offline…')
        self.worker.start()

    def set_running(self, running):
        for widget in [self.device, self.refresh, self.mode, self.hints, self.names, self.quiet,
                       self.draft_minutes, self.start]:
            widget.setEnabled(not running)
        self.stop.setEnabled(running)

    def stop_session(self):
        if self.worker:
            set_text(self.status, 'Đang hoàn tất đoạn cuối…')
            self.stop.setEnabled(False)
            self.worker.stop()

    def show_error(self, message):
        self.has_error = True
        set_text(self.status, 'Lỗi: {message}', message=message)

    @QtCore.pyqtSlot(str)
    def show_status(self, message):
        set_text(self.status, message)

    def session_finished(self):
        self.models = self.worker.models
        self.set_running(False)
        self.meter.setValue(0)
        if not self.has_error:
            set_text(self.status, 'Đã dừng · nội dung ở trong bộ nhớ cho đến khi đóng app')
        resolved = self.finish_draft()
        if not resolved:
            self.pending_close = False
        if self.pending_close:
            self.close()

    def flush_draft(self):
        if self.draft_session and self.draft_session.update():
            set_text(self.draft_feedback, 'Đã tự lưu bản tạm lúc {time}', time=time.strftime('%H:%M'))
            self.draft_feedback.setToolTip('')

    def create_draft(self):
        if not (self.draft_session.has_content if self.draft_session else self.rows):
            notice('information', self, 'Chưa có bản dịch', 'Chưa có nội dung để tạo bản tạm.')
            return
        try:
            path = (self.draft_session.snapshot() if self.draft_session
                    else DraftSession().snapshot(list(self.rows.items())))
            set_text(self.status, 'Đã tạo bản tạm · {file}', file=path.name)
        except (OSError, ValueError) as e:
            notice('warning', self, 'Không tạo được bản tạm', str(e))

    def finish_draft(self):
        if not self.draft_session:
            return True
        if not self.draft_session.has_content:
            self.draft_session = None
            return True
        box = DraftDecisionDialog(self)
        keep = box.exec_() == W.QDialog.Accepted
        try:
            if keep:
                path = self.draft_session.keep()
                set_text(self.status, 'Đã giữ bản tạm · {file}', file=path.name)
            else:
                existed = self.draft_session.active.is_file()
                self.draft_session.discard()
                set_text(self.status, 'Đã đưa bản tạm tự động vào Thùng rác' if existed
                         else 'Đã dừng · chưa lưu bản tạm')
            self.draft_session = None
            set_text(self.draft_feedback, '')
            return True
        except (OSError, ValueError) as e:
            notice('warning', self, 'Chưa chuyển được bản tạm',
                   ui_language.message(str(e)) + '\n' + tr('Nội dung bản tạm vẫn được giữ để bạn có thể thử lại.'))
            return False

    def on_level(self, rms):
        self.meter.setValue(max(0, min(100, int((20 * __import__('math').log10(max(rms, 1e-6)) + 60) / 60 * 100))))

    def on_caption(self, cap):
        key = (self.session, cap.id)
        if self.draft_session and cap.source:
            self.draft_session.record(key, cap)
        if cap.source:
            self.rows[key] = cap
        else:
            self.rows.pop(key, None)
        if len(self.rows) > 2000:
            self.rows.popitem(last=False)
            if not self.draft_session:
                set_text(self.status, 'Danh sách chỉ giữ 2.000 đoạn gần nhất.')
        set_text(self.metrics, 'Xử lý: {processing:.1f}s  ·  Tuổi âm thanh: {age:.1f}s',
                 processing=cap.processing, age=cap.age)
        self.render()

    def render(self):
        recent = list(self.rows.items())[-85:]
        self.history.present(recent)
        if self.subtitle.isVisible():
            self.subtitle.history.present(recent)

    def toggle_overlay(self, show):
        if show:
            self.subtitle.show()
            self.subtitle.history.following = True
            self.render()
            self.subtitle.raise_()
        else:
            self.subtitle.hide()

    def tick(self):
        now = time.monotonic()
        if self.draft_session and self.worker and self.worker.isRunning() and now >= self.next_draft_save:
            try:
                self.flush_draft()
                self.next_draft_save = now + self.draft_minutes.value() * 60
            except (OSError, ValueError) as e:
                self.next_draft_save = now + 10
                set_text(self.draft_feedback, 'Chưa ghi được bản tạm')
                self.draft_feedback.setToolTip(ui_language.message(str(e)))
        if self.worker and self.worker.isRunning():
            seconds = int(time.monotonic() - self.started_at)
            self.clock.setText(f'{seconds//60:02}:{seconds%60:02}')

    def clear_history(self):
        if self.rows and not confirm(self, 'Xóa nội dung?',
                                     'Nội dung đang hiển thị và bản tạm tự động của phiên này sẽ bị bỏ.'):
            return
        if self.draft_session:
            try:
                self.draft_session.discard()
                set_text(self.draft_feedback, '')
            except (OSError, ValueError) as e:
                notice('warning', self, 'Chưa chuyển được bản tạm', str(e))
                return
        self.rows.clear()
        self.render()

    def export_history(self):
        if not self.rows:
            notice('information', self, 'Chưa có bản dịch', 'Bắt đầu dịch cuộc họp để có nội dung cần lưu.')
            return
        options = ExportDialog(self)
        if options.exec_() != W.QDialog.Accepted:
            return
        suffix = options.format.currentData()
        filters = {'.txt': 'Văn bản UTF-8 (*.txt)', '.md': 'Markdown UTF-8 (*.md)',
                   '.docx': 'Microsoft Word (*.docx)'}
        filename, _ = W.QFileDialog.getSaveFileName(self, tr('Lưu bản dịch'),
                            str(EXPORT_DIR / ('Ban-dich-cuoc-hop'+suffix)), tr(filters[suffix]))
        if not filename:
            return
        if Path(filename).suffix.lower() != suffix:
            filename += suffix
            if Path(filename).exists() and not confirm(self, 'Thay thế file?',
                    'File đã tồn tại. Bạn muốn thay thế nội dung?'):
                return
        try:
            export_transcript(filename, list(self.rows.items()), english=options.english.isChecked(),
                              timestamps=options.timestamps.isChecked())
            set_text(self.status, 'Đã lưu bản dịch · {file}', file=Path(filename).name)
        except (OSError, ValueError) as e:
            notice('warning', self, 'Không lưu được bản dịch', str(e))

    def convert_file(self):
        source, _ = W.QFileDialog.getOpenFileName(self, tr('Chọn file bản dịch'), str(HOME_DIR),
                                                 tr('Văn bản và Markdown (*.txt *.md)'))
        if not source:
            return
        target, _ = W.QFileDialog.getSaveFileName(self, tr('Lưu file Word'),
                            str(EXPORT_DIR / (Path(source).stem+'.docx')), 'Microsoft Word (*.docx)')
        if not target:
            return
        if Path(target).suffix.lower() != '.docx':
            target += '.docx'
            if Path(target).exists() and not confirm(self, 'Thay thế file?',
                    'File Word đã tồn tại. Bạn muốn thay thế nội dung?'):
                return
        try:
            convert_to_word(source, target)
            set_text(self.status, 'Đã tạo file Word · {file}', file=Path(target).name)
        except (OSError, ValueError) as e:
            notice('warning', self, 'Không chuyển được sang Word', str(e))

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.pending_close = True
            self.stop_session()
            event.ignore()
            return
        if not self.finish_draft():
            event.ignore()
            return
        if self.written.worker:
            self.written.closing = True
            event.ignore()
            return
        if self.api_connection.worker:
            self.api_connection.closing = True
            event.ignore()
            return
        self.api_connection.disconnect()
        self.save_settings()
        self.settings_window.close()
        self.subtitle.close()
        event.accept()

    def close_after_translation(self):
        self.close()

    def close_after_connection(self):
        if self.api_connection.closing:
            self.close()


def main():
    try:
        ensure_dirs()
    except OSError as e:
        ctypes.windll.user32.MessageBoxW(None, f'Không mở được {HOME_DIR}\n{e}', 'ClearBridge', 0x10)
        return 1
    set_app_id = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
    set_app_id.argtypes = [wintypes.LPCWSTR]
    set_app_id(APP_ID)
    W.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling)
    W.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps)
    app = W.QApplication(sys.argv)
    app.setApplicationName('ClearBridge')
    app.setApplicationVersion(VERSION)
    icon = QtGui.QIcon(str(Path(getattr(sys, '_MEIPASS', ROOT)) / 'assets/clearbridge.png'))
    if icon.isNull() or icon.pixmap(32, 32).isNull():
        icon = QtGui.QIcon(str(ROOT / 'assets/clearbridge.ico'))
    app.setWindowIcon(icon)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    # Register the installed Windows fonts as a fallback for offscreen diagnostics.
    fonts = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    for name in ['segoeui.ttf', 'segoeuib.ttf']:
        if (fonts / name).exists():
            QtGui.QFontDatabase.addApplicationFont(str(fonts / name))
    window = MainWindow()
    window.show()
    if '--self-test' in sys.argv:
        import numpy as np
        from meeting_language import reply_options
        from scipy.io.wavfile import read
        from scipy.signal import resample_poly
        dest = HOME_DIR / 'Diagnostics'
        dest.mkdir(exist_ok=True)
        report = {}
        try:
            model = LocalModels()
            sample_rate, pcm = read(ROOT / 'samples/english-test.wav')
            divisor = math.gcd(sample_rate, 16000)
            audio = resample_poly(pcm.astype(np.float32) / 32768, 16000 // divisor, sample_rate // divisor)
            text, uncertain = model.recognize(audio)
            translation = model.translate(text)
            assert 'invoice' in text.lower() and 'deployment' in text.lower(), text
            assert 'hóa đơn' in translation.lower() and 'triển khai' in translation.lower(), translation
            from core import TextTranslator
            reverse = TextTranslator('vi-en').translate('Linh sẽ kiểm tra lỗi vào ngày mai.', ('Linh',))
            assert 'Linh' in reverse and 'tomorrow' in reverse.lower(), reverse
            assert not window.windowIcon().pixmap(32, 32).isNull()
            idiom = model.translate('I already hit it twice and got the same error.')
            assert 'thử' in idiom and 'uống' not in idiom, idiom
            options = reply_options('How should we fix it?', ['The API endpoint is failing.'])
            assert options and 'failing request' in options[0][1], options
            from docx import Document
            accent_sample = 'Tiếng Việt giữ nguyên dấu: Nguyễn, Đặng, ă â đ ê ô ơ ư, hóa đơn, cuộc họp.'
            cap = Caption(1, text, accent_sample, True, 0, 0, 0)
            for suffix in ['.txt', '.md', '.docx']:
                export_transcript(dest / ('unicode-test'+suffix), [((1,1),cap)])
            convert_to_word(dest/'unicode-test.md', dest/'converted.docx')
            doc = Document(dest/'converted.docx')
            assert accent_sample in '\n'.join(p.text for p in doc.paragraphs)
            original_language = ui_language.language
            try:
                ui_language.language = 'en'
                window.refresh_language()
                assert 'Start translation' in window.start.text()
                assert window.settings_window.windowTitle() == 'ClearBridge · Settings'
            finally:
                ui_language.language = original_language
                window.refresh_language()
            if W.QApplication.platformName() == 'windows':
                # The unattended packaging probe can run on an inactive desktop.
                # Native z-order is checked separately on an interactive window.
                original_pin = window.pin.isChecked()
                try:
                    for pinned in (True, False):
                        assert set_windows_topmost(window, pinned)
                finally:
                    set_windows_topmost(window, original_pin)
            probe = DraftSession()
            probe.update([((1,1),cap)])
            probe.record((1, 2), Caption(2, text, 'Phụ đề cuối phiên.', True, 62, 0, 0))
            probe.update()
            assert 'Phụ đề cuối phiên' in probe.active.read_text(encoding='utf-8')
            probe.discard()
            assert not probe.active.exists()
            app.processEvents()
            window.grab().save(str(dest / 'window.png'))
            report = {'passed': True, 'english': text, 'vietnamese': translation,
                      'devices': window.device.count(), 'offline': True,
                      'unicode_exports_and_word_conversion': True,
                      'windows_recycle_bin': True, 'data_directory': str(HOME_DIR),
                      'written_translation': reverse, 'meeting_idiom': idiom,
                      'contextual_reply': options[0][1], 'periodic_draft': True,
                      'bilingual_settings': True,
                      'window_pin_win32': W.QApplication.platformName() == 'windows'}
        except Exception:
            report = {'passed': False, 'error': traceback.format_exc()}
        (dest / 'self-test.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        window.close()
        return 0 if report['passed'] else 1
    sys.exit(app.exec_())


if __name__ == '__main__':
    sys.exit(main())
