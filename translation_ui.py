"""Offline text translator and hover cards for meeting questions."""
import html
import re
from difflib import SequenceMatcher

from core import TextTranslator
from meeting_language import name_pattern, protected_names, reply_options
from PyQt5 import QtCore, QtGui, QtWidgets as W
import ui_language
from ui_language import text as tr, set_text
from openai_text import OpenAIError, translate as translate_openai


class TranslateWorker(QtCore.QThread):
    def __init__(self, text, names, model, parent, cloud_key=''):
        super().__init__(parent)
        self.text, self.names, self.model = text, names, model
        self.result = ''
        self.alternatives = ()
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
                self.result, self.alternatives = self.model.translate_written(self.text, self.names)
            if not self.result:
                self.error = 'Chưa dịch được nội dung này.'
        except OpenAIError as error:
            self.error = str(error)
        except Exception:
            self.error = 'Chưa dịch được nội dung này.'
        finally:
            self.cloud_key = ''


WORD_CHOICES = (
    ('fix', 'resolve', 'address'), ('fixed', 'resolved', 'addressed'),
    ('fixing', 'resolving', 'addressing'), ('fixes', 'resolves', 'addresses'),
    ('issue', 'problem', 'concern'), ('issues', 'problems', 'concerns'),
    ('bug', 'defect', 'error'), ('bugs', 'defects', 'errors'),
    ('check', 'review', 'verify', 'double-check'), ('checked', 'reviewed', 'verified'),
    ('investigate', 'look into', 'examine'), ('investigated', 'looked into', 'examined'),
    ('need', 'require'), ('assistance', 'help', 'support'),
    ('colleague', 'coworker', 'teammate'), ('colleagues', 'coworkers', 'teammates'),
    ('share', 'send', 'provide'), ('finish', 'complete', 'wrap up'),
    ('let you know', 'update you', 'get back to you'),
    ('to fix', 'to resolve', 'to address', 'to correct'),
    ('as soon as possible', 'at the earliest opportunity'),
)


class TranslationOutput(W.QPlainTextEdit):
    word_clicked = QtCore.pyqtSignal(QtGui.QTextCursor, QtCore.QPoint)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if event.button() == QtCore.Qt.LeftButton:
            cursor = self.textCursor()
            if not cursor.hasSelection():
                cursor.select(QtGui.QTextCursor.WordUnderCursor)
            if cursor.selectedText().strip():
                self.word_clicked.emit(cursor, event.globalPos())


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
        self.alternatives = ()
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
        self.clear_button = W.QPushButton('×')
        self.clear_button.setObjectName('clearWritten')
        self.clear_button.setFixedWidth(38)
        self.clear_button.setAccessibleName('Xóa văn bản dịch')
        self.clear_button.setToolTip('Xóa văn bản dịch')
        self.clear_button.setEnabled(False)
        self.clear_button.clicked.connect(self.clear_text)
        actions.addWidget(self.clear_button)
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
        self.target = TranslationOutput()
        self.target.setReadOnly(True)
        self.target.setPlaceholderText('Bản dịch tiếng Anh sẽ hiện ở đây.')
        self.target.setAccessibleName('Bản dịch tiếng Anh')
        self.target.setToolTip('Bấm một từ hoặc bôi đen một cụm từ để xem cách diễn đạt khác.')
        self.target.word_clicked.connect(self.show_word_choices)
        layout.addWidget(self.target, 1)
        self.alternatives_button = W.QPushButton('Cách diễn đạt')
        self.alternatives_button.setEnabled(False)
        self.alternatives_button.setToolTip('Chọn một cách dịch khác cho cả câu.')
        self.alternatives_button.clicked.connect(self.show_sentence_choices)
        layout.addWidget(self.alternatives_button)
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
        self.clear_button.setEnabled(bool(size))
        self.translate_button.setEnabled(valid)
        self.refresh_connection()
        self.copy_button.setEnabled(False)
        self.alternatives_button.setEnabled(False)
        self.alternatives = ()
        self.target.clear()
        self.showing_count = True
        self.refresh_number_locale()
        self.timer.stop()
        if valid:
            self.timer.start()

    def clear_text(self):
        self.current_request = None
        self.result_online = False
        self.source.clear()
        self.source.setFocus(QtCore.Qt.OtherFocusReason)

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
            self.alternatives = worker.alternatives
            self.alternatives_button.setEnabled(bool(self.alternatives))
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

    def show_choices(self, cursor, choices, position):
        menu = W.QMenu(self.target)
        menu.addSection(tr('Cách diễn đạt'))
        original = self.target.toPlainText()
        for replacement in choices:
            action = menu.addAction(replacement.replace('&', '&&'))
            action.triggered.connect(lambda _=False, value=replacement: self.apply_choice(cursor, original, value))
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(position)

    def show_sentence_choices(self):
        if self.alternatives:
            cursor = self.target.textCursor()
            cursor.select(QtGui.QTextCursor.Document)
            position = self.alternatives_button.mapToGlobal(self.alternatives_button.rect().bottomLeft())
            self.show_choices(cursor, self.alternatives, position)

    def show_word_choices(self, cursor, position):
        if cursor.selectedText().casefold() == 'to' and not cursor.atBlockEnd():
            phrase = QtGui.QTextCursor(cursor)
            phrase.setPosition(cursor.selectionStart())
            phrase.movePosition(QtGui.QTextCursor.NextWord, QtGui.QTextCursor.KeepAnchor)
            phrase.movePosition(QtGui.QTextCursor.EndOfWord, QtGui.QTextCursor.KeepAnchor)
            if any(phrase.selectedText().casefold() in group for group in WORD_CHOICES):
                cursor = phrase
        selected = cursor.selectedText()
        if name_pattern(self.request()[1]).search(selected):
            return
        folded = selected.casefold()
        choices = next((group for group in WORD_CHOICES if folded in group), ())
        replacements = self.contextual_choices(cursor)
        replacements.extend(word.capitalize() if selected[0].isupper() else word for word in choices if word != folded)
        if replacements:
            self.target.setTextCursor(cursor)
            self.show_choices(cursor, list(dict.fromkeys(replacements))[:6], position)

    def contextual_choices(self, cursor):
        if not self.alternatives:
            return []
        prefix = QtGui.QTextCursor(self.target.document())
        prefix.setPosition(cursor.selectionStart(), QtGui.QTextCursor.KeepAnchor)
        start = len(prefix.selectedText())
        end = start + len(cursor.selectedText())
        tokenize = re.compile(r"\w+(?:['’]\w+)*|[^\w\s]")
        original = list(tokenize.finditer(self.target.toPlainText()))
        words = [token[0] for token in original]
        replacements = []
        for alternative in self.alternatives:
            offsets = list(tokenize.finditer(alternative))
            edits = [change for change in SequenceMatcher(a=words, b=[token[0] for token in offsets]).get_opcodes()
                     if change[0] != 'equal']
            if len(edits) == 1:
                kind, first, last, new_first, new_last = edits[0]
                if (kind == 'replace' and 0 < new_last - new_first <= 5 and
                        (original[first].start(), original[last - 1].end()) == (start, end)):
                    replacements.append(alternative[offsets[new_first].start():offsets[new_last - 1].end()])
        return replacements

    def apply_choice(self, cursor, original, replacement):
        if self.target.toPlainText() != original:
            return
        cursor.insertText(replacement)
        self.target.setTextCursor(cursor)
        self.alternatives = ()
        self.alternatives_button.setEnabled(False)
        set_text(self.message, 'Đã đổi cách diễn đạt')


class MeetingHistory(W.QTextBrowser):
    def __init__(self, compact=False):
        super().__init__()
        self.compact = compact
        self.replies = {}
        self.following = True
        self.rows = []
        self.visible_count = 0
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(self.open_reply)
        self.verticalScrollBar().sliderReleased.connect(self.follow_if_at_bottom)

    def navigation(self):
        controls = W.QHBoxLayout()
        controls.setSpacing(6)
        up = W.QPushButton('↑')
        up.setObjectName('captionNav')
        up.setToolTip('Lên vài đoạn phụ đề')
        up.setAccessibleName('Lên vài đoạn phụ đề')
        up.clicked.connect(self.earlier)
        latest = W.QPushButton('↓')
        latest.setObjectName('captionNav')
        latest.setToolTip('Về phụ đề mới nhất và tiếp tục tự cuộn')
        latest.setAccessibleName('Về phụ đề mới nhất và tiếp tục tự cuộn')
        latest.clicked.connect(self.latest)
        controls.addWidget(up)
        controls.addWidget(latest)
        return controls

    def earlier(self):
        bar = self.verticalScrollBar()
        if bar.value() == bar.minimum():
            return
        self.following = False
        average = self.document().size().height() / max(1, self.visible_count)
        bar.setValue(bar.value() - round(average * 3))

    def latest(self):
        self.following = True
        self.render_rows()

    def follow_if_at_bottom(self):
        bar = self.verticalScrollBar()
        if bar.value() == bar.maximum():
            if not self.following:
                self.latest()
        else:
            self.following = False

    def wheelEvent(self, event):
        super().wheelEvent(event)
        if not event.modifiers() & QtCore.Qt.ControlModifier:
            self.follow_if_at_bottom()

    def scroll_to_end(self):
        if self.following:
            bar = self.verticalScrollBar()
            bar.setValue(bar.maximum())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.scroll_to_end()

    def present(self, rows):
        self.rows = rows
        if not rows:
            self.following = True
        if self.following:
            self.render_rows()

    def render_rows(self):
        self.replies = {}
        if not self.rows:
            self.visible_count = 0
            guide = '' if self.compact else (
                f'<p>{tr("Chọn loa hoặc tai nghe của cuộc họp trong <b>Cài đặt</b>, rồi bấm <b>Bắt đầu dịch</b>.")}</p>'
                f'<p>{tr("App nghe mọi âm thanh phát qua thiết bị đã chọn.")}</p>')
            self.setHtml(f'<div style="margin:24px; color:#71859a;">'
                         f'<p style="font-size:23px; color:#203347;">{tr("Phụ đề cuộc họp sẽ hiện ở đây")}</p>{guide}</div>')
            return

        blocks = []
        self.visible_count = min(80, len(self.rows))
        first = len(self.rows) - self.visible_count
        for index in range(first, len(self.rows)):
            (session, row), cap = self.rows[index]
            newest = index == len(self.rows) - 1
            seconds = int(cap.elapsed)
            tag = tr('Đã chốt' if cap.final else 'Đang dịch')
            if cap.uncertain:
                tag += ' · ' + tr('? Cần kiểm tra')
            if newest:
                tag = tr('Mới nhất') + ' · ' + tag
            recent = [earlier.source for (earlier_session, _), earlier in self.rows[max(0, index - 5):index]
                      if earlier_session == session and earlier.final and not earlier.uncertain]
            options = reply_options(cap.source, recent, cap.uncertain) if cap.final else ()
            source, translated = html.escape(cap.source), html.escape(cap.translation)
            color = '#183d36' if newest else '#203347'
            if options:
                link = f'clearbridge-reply:{session}-{row}'
                self.replies[link] = options
                tag += f' · <a href="{link}" style="color:#087765">{tr("Gợi ý trả lời")}</a>'
                source = f'<a href="{link}" style="color:#526b83; text-decoration:none">{source}</a>'
                translated = f'<a href="{link}" style="color:{color}; text-decoration:none">{translated}</a>'
            background = '#dcf5ed' if newest else '#ffffff'
            blocks.append(f'''<table width="100%" cellspacing="0" cellpadding="8"><tr><td bgcolor="{background}">
                <p style="color:#506f69; font-size:12px; margin:0;">{seconds//60:02}:{seconds%60:02} · {tag}</p>
                <p style="color:{color}; font-size:{20 if self.compact else 21}px; margin:3px 0;">{translated}</p>
                <p style="color:#526b83; font-size:14px; margin:0;">{source}</p>
                </td></tr></table><hr style="color:#e4edf1;"/>''')
        self.setHtml(''.join(blocks))
        self.scroll_to_end()
        QtCore.QTimer.singleShot(0, self.scroll_to_end)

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
        W.QToolTip.hideText()
        popup = W.QDialog(self, QtCore.Qt.Popup | QtCore.Qt.FramelessWindowHint)
        popup.setObjectName('replyPopup')
        popup.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        heading = tr('Gợi ý trả lời bằng tiếng Anh')
        popup.setAccessibleName(heading)
        layout = W.QVBoxLayout(popup)
        layout.setContentsMargins(14, 10, 14, 14)
        header = W.QHBoxLayout()
        title = W.QLabel(heading)
        title.setObjectName('replyTitle')
        header.addWidget(title, 1)
        close = W.QPushButton('×')
        close.setObjectName('replyClose')
        close.setAccessibleName(tr('Đóng'))
        close.setToolTip(tr('Đóng'))
        close.clicked.connect(popup.close)
        header.addWidget(close)
        layout.addLayout(header)
        for label, answer in options:
            card = W.QFrame()
            card.setObjectName('replyCard')
            content = W.QVBoxLayout(card)
            category = W.QLabel(tr(label))
            category.setObjectName('replyCategory')
            content.addWidget(category)
            response = W.QLabel(answer)
            response.setObjectName('replyAnswer')
            response.setWordWrap(True)
            response.setTextFormat(QtCore.Qt.PlainText)
            response.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse | QtCore.Qt.TextSelectableByKeyboard)
            content.addWidget(response)
            copy = W.QPushButton(tr('Sao chép câu trả lời'))
            copy.setObjectName('copyReply')
            copy.clicked.connect(lambda _=False, value=answer, button=copy: self.copy_reply(value, button))
            content.addWidget(copy, alignment=QtCore.Qt.AlignRight)
            layout.addWidget(card)

        point = QtGui.QCursor.pos()
        if not self.viewport().rect().contains(self.viewport().mapFromGlobal(point)):
            point = self.viewport().mapToGlobal(self.viewport().rect().center())
        screen = W.QApplication.screenAt(point) or W.QApplication.primaryScreen()
        bounds = screen.availableGeometry()
        popup.setFixedWidth(min(390, bounds.width()))
        popup.adjustSize()
        x = max(bounds.left(), min(point.x() + 6, bounds.right() - popup.width() + 1))
        y = max(bounds.top(), min(point.y() + 8, bounds.bottom() - popup.height() + 1))
        popup.move(x, y)
        popup.show()

    @staticmethod
    def copy_reply(value, button):
        W.QApplication.clipboard().setText(value)
        set_text(button, 'Đã sao chép')
