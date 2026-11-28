"""A recoverable active draft, explicitly kept snapshots, and Windows recycling."""
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from paths import TEMP_DIR, DRAFT_DIR, ensure_dirs
from storage import atomic_write, export_transcript, transcript_text


def recycle_file(path):
    """Only recycle app-owned files; never substitute a permanent delete."""
    from send2trash.win.modern import send2trash
    path = Path(path).resolve()
    allowed = [TEMP_DIR.resolve(), DRAFT_DIR.resolve()]
    if not any(path.is_relative_to(root) for root in allowed):
        raise ValueError('Chỉ có thể đưa bản nháp của ClearBridge vào Thùng rác')
    if not path.is_file() or path.is_symlink():
        raise ValueError('Không tìm thấy file bản nháp hợp lệ')
    send2trash(str(path))
    if path.exists():
        raise OSError('Windows chưa chuyển được bản nháp vào Thùng rác; file vẫn được giữ nguyên')


class DraftSession:
    def __init__(self):
        ensure_dirs()
        stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d-%H%M%S')
        self.name = 'ClearBridge-' + stamp + '-' + uuid.uuid4().hex[:8]
        self.active = TEMP_DIR / (self.name + '.md')
        self.snapshot_count = 0
        self.pending = {}
        self.last_written = (0, 0)

    @property
    def has_content(self):
        return bool(self.pending) or self.active.is_file()

    def record(self, key, caption):
        if key > self.last_written and caption.final and caption.translation:
            self.pending[key] = caption

    def update(self, rows=()):
        for key, caption in rows:
            self.record(key, caption)
        if not self.pending:
            return False
        existing = self.active.read_bytes() if self.active.is_file() else b''
        additions = transcript_text(sorted(self.pending.items()), markdown=True,
                                    continued_session=self.last_written[0] if existing else None)
        separator = b'\n' if existing else b''
        atomic_write(self.active, existing + separator + additions.encode('utf-8'))
        self.last_written = max(self.pending)
        self.pending.clear()
        return True

    def _next_snapshot(self):
        self.snapshot_count += 1
        return DRAFT_DIR / f'{self.name}-{self.snapshot_count:03}.md'

    def snapshot(self, rows=()):
        if not rows and not self.has_content:
            raise ValueError('Chưa có nội dung để tạo bản nháp')
        target = self._next_snapshot()
        if self.has_content:
            self.update()
            atomic_write(target, self.active.read_bytes())
        else:
            export_transcript(target, rows)
        return target

    def keep(self, rows=()):
        self.update(rows)
        if not self.active.is_file():
            raise ValueError('Chưa có nội dung để giữ bản tạm')
        target = self._next_snapshot()
        self.active.replace(target)
        return target

    def discard(self):
        if self.active.exists():
            recycle_file(self.active)
        self.pending.clear()
        self.last_written = (0, 0)
