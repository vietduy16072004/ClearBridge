"""Translate app-owned widget copy without rebuilding windows or touching transcripts."""
import re

language = 'vi'

ENGLISH = {
    'ClearBridge · Dịch cuộc họp offline': 'ClearBridge · Offline meeting translation',
    'ClearBridge · Phụ đề nổi': 'ClearBridge · Floating captions',
    'ClearBridge · Cài đặt': 'ClearBridge · Settings',
    'Cài đặt': 'Settings',
    'Ghim cửa sổ lên trên cùng': 'Keep window on top',
    'Bỏ ghim cửa sổ': 'Unpin window',
    'Không đổi được trạng thái ghim cửa sổ.': 'Could not change the window pin state.',
    'Ngôn ngữ giao diện': 'Interface language',
    'Đóng': 'Close',
    'TIẾNG ANH  →  TIẾNG VIỆT': 'ENGLISH  →  VIETNAMESE',
    '●  Hoàn toàn offline': '●  Fully offline',
    'Ẩn khung dịch': 'Hide text translation',
    'Hiện khung dịch': 'Show text translation',
    'Thiết bị đang phát âm thanh cuộc họp': 'Meeting audio output',
    'Thiết bị âm thanh cuộc họp': 'Meeting audio device',
    'Chế độ xử lý': 'Caption mode',
    'Làm mới': 'Refresh',
    'Nhanh · phụ đề liên tục': 'Fast · Live captions',
    'Kỹ hơn · dịch khi ngắt câu': 'More accurate · Translate at pauses',
    'Từ vựng gợi ý': 'Vocabulary hints',
    'Tên riêng cần giữ': 'Names to preserve',
    'Ví dụ: Project Atlas, invoice, deployment, API': 'Example: Project Atlas, invoice, deployment, API',
    'Gợi ý thuật ngữ, tên sản phẩm và từ viết tắt cho nhận dạng giọng nói.': 'Help speech recognition with terms, product names, and abbreviations.',
    'Giữ cách viết tên khi nhận dạng được. Ngăn cách các tên bằng dấu phẩy.': 'Preserve the spelling of recognized names. Separate names with commas.',
    'Tăng độ nhạy với giọng nhỏ': 'Boost quiet voices',
    'Tăng âm có giới hạn và giảm ngưỡng phát hiện giọng nói. Có thể nhạy hơn với tiếng nền.': 'Boost quiet speech and lower the detection threshold. This may pick up more background noise.',
    'Mở cửa sổ phụ đề nổi': 'Show floating captions',
    'Tự lưu bản tạm mỗi': 'Autosave draft every',
    ' phút': ' min',
    'Khoảng thời gian tự lưu bản tạm': 'Draft autosave interval',
    '▶  Bắt đầu dịch': '▶  Start translation',
    '■  Dừng': '■  Stop',
    'Sẵn sàng · không dùng micro và không lưu âm thanh': 'Ready · No microphone or audio recording',
    'NỘI DUNG CUỘC HỌP': 'MEETING TRANSCRIPT',
    'Dữ liệu chỉ ở trên máy': 'Data stays on this computer',
    'Thời gian xử lý không bao gồm thời gian chờ đủ lời nói. Tuổi âm thanh là thời gian từ mẫu cuối đến lúc có phụ đề.': 'Processing time excludes waiting for speech. Audio age measures the time between the final audio sample and the caption.',
    'Bấm Gợi ý trả lời để đọc câu tiếng Anh.': 'Click Suggested replies to read the English text.',
    'Xóa nội dung': 'Clear transcript',
    'Chuyển sang Word': 'Convert to Word',
    'Chọn file TXT hoặc MD đã lưu để tạo file Word, giữ nguyên file gốc.': 'Create a Word document from a saved TXT or MD file. The original stays intact.',
    'Dữ liệu: {path}': 'Data: {path}',
    'Tạo bản tạm': 'Create draft',
    'Mở thư mục dữ liệu': 'Open data folder',
    'Chưa thấy thiết bị phát. Kết nối loa/tai nghe rồi bấm Làm mới.': 'No playback device found. Connect speakers or headphones, then select Refresh in Settings.',
    'Không đọc được thiết bị: {error}': 'Could not read audio devices: {error}',
    'Không mở được thư mục dữ liệu': 'Could not open the data folder',
    'Đang nghe âm thanh cuộc họp…': 'Listening to meeting audio…',
    'Đang khởi động mô hình offline…': 'Starting offline models…',
    'Đang hoàn tất đoạn cuối…': 'Finishing the last caption…',
    'Lỗi: {message}': 'Error: {message}',
    'Đã dừng · nội dung ở trong bộ nhớ cho đến khi đóng app': 'Stopped · Transcript stays in memory until you close the app',
    'Đã tự lưu bản tạm lúc {time}': 'Draft autosaved at {time}',
    'Chưa có bản dịch': 'No translation yet',
    'Chưa có nội dung để tạo bản tạm.': 'There is no transcript to save as a draft.',
    'Đã tạo bản tạm · {file}': 'Draft created · {file}',
    'Không tạo được bản tạm': 'Could not create the draft',
    'Đã giữ bản tạm · {file}': 'Draft kept · {file}',
    'Đã đưa bản tạm tự động vào Thùng rác': 'Autosaved draft moved to the Recycle Bin',
    'Đã dừng · chưa lưu bản tạm': 'Stopped · No draft saved',
    'Chưa chuyển được bản tạm': 'Could not move the draft',
    'Nội dung bản tạm vẫn được giữ để bạn có thể thử lại.': 'The draft is still available. You can try again.',
    'Danh sách chỉ giữ 2.000 đoạn gần nhất.': 'The list keeps the latest 2,000 captions.',
    'Xử lý: {processing:.1f}s  ·  Tuổi âm thanh: {age:.1f}s': 'Processing: {processing:.1f}s  ·  Audio age: {age:.1f}s',
    'Phụ đề cuộc họp sẽ hiện ở đây': 'Meeting captions will appear here',
    'Chọn loa hoặc tai nghe của cuộc họp trong <b>Cài đặt</b>, rồi bấm <b>Bắt đầu dịch</b>.': 'Choose your meeting speakers or headphones in <b>Settings</b>, then select <b>Start translation</b>.',
    'App nghe mọi âm thanh phát qua thiết bị đã chọn.': 'The app listens to all sound played through the selected device.',
    'Đã chốt': 'Final',
    'Đang dịch': 'Translating',
    '? Cần kiểm tra': '? Check recognition',
    'Gợi ý trả lời': 'Suggested replies',
    'Chưa ghi được bản tạm': 'Could not autosave the draft',
    'Xóa nội dung?': 'Clear transcript?',
    'Nội dung đang hiển thị và bản tạm tự động của phiên này sẽ bị bỏ.': 'This clears the displayed transcript and discards the current session’s autosaved draft.',
    'Bắt đầu dịch cuộc họp để có nội dung cần lưu.': 'Start a meeting translation to create a transcript you can save.',
    'Văn bản UTF-8 (*.txt)': 'UTF-8 text (*.txt)',
    'Lưu bản dịch': 'Save transcript',
    'Thay thế file?': 'Replace file?',
    'File đã tồn tại. Bạn muốn thay thế nội dung?': 'The file already exists. Do you want to replace it?',
    'Đã lưu bản dịch · {file}': 'Transcript saved · {file}',
    'Không lưu được bản dịch': 'Could not save the transcript',
    'Chọn file bản dịch': 'Choose a transcript file',
    'Văn bản và Markdown (*.txt *.md)': 'Text and Markdown (*.txt *.md)',
    'Lưu file Word': 'Save Word document',
    'File Word đã tồn tại. Bạn muốn thay thế nội dung?': 'The Word document already exists. Do you want to replace it?',
    'Đã tạo file Word · {file}': 'Word document created · {file}',
    'Không chuyển được sang Word': 'Could not convert to Word',
    'Phụ đề tiếng Việt sẽ xuất hiện ở đây': 'Vietnamese captions will appear here',
    'Kéo cửa sổ này đến vị trí thuận tiện trong cuộc họp.': 'Drag this window to a convenient spot during the meeting.',
    'Định dạng file': 'File format',
    'Văn bản · TXT · UTF-8': 'Plain text · TXT · UTF-8',
    'Lưu kèm câu tiếng Anh để đối chiếu': 'Include the original English',
    'Kèm mốc thời gian': 'Include timestamps',
    'Mặc định chỉ lưu bản dịch tiếng Việt.\nFile giữ nguyên dấu và có thể mở lại sau cuộc họp.': 'The Vietnamese translation is saved by default.\nThe file retains Vietnamese accents and can be opened after the meeting.',
    'Hủy': 'Cancel',
    'Chọn nơi lưu…': 'Choose save location…',
    'Tạo bản tạm khi dừng?': 'Keep the session draft?',
    'Giữ bản tạm của phiên vừa kết thúc?': 'Keep the draft from this session?',
    'Giữ bản tạm để lưu phụ đề đã chốt từ đầu phiên. Nếu không giữ, file tự lưu sẽ chuyển vào Thùng rác Windows. Các bản lưu thủ công vẫn được giữ.': 'Keep the draft to save all final captions. Discard sends the autosaved file to the Recycle Bin. Manually saved drafts are kept.',
    'Không giữ · Thùng rác': 'Discard · Recycle Bin',
    'Giữ bản tạm': 'Keep draft',
    'Dịch văn bản': 'Text translation',
    'Tiếng Việt': 'Vietnamese',
    'Tiếng Anh': 'English',
    'Văn bản tiếng Việt': 'Vietnamese text',
    'Bản dịch tiếng Anh': 'English translation',
    'Nhập hoặc dán câu bạn muốn nói…': 'Type or paste what you want to say…',
    'Bản dịch tiếng Anh sẽ hiện ở đây.': 'The English translation will appear here.',
    'Dịch ngay': 'Translate now',
    'Sao chép tiếng Anh': 'Copy English',
    'Xóa văn bản dịch': 'Clear translation text',
    '0 / 2.500': '0 / 2,500',
    '{count} / 2.500': '{count} / 2,500',
    'Tối đa 2.500 ký tự mỗi lượt.': 'Up to 2,500 characters per translation.',
    'Đang dịch…': 'Translating…',
    'Đã dịch': 'Translated',
    'Đã sao chép': 'Copied',
    'Chưa dịch được nội dung này.': 'Could not translate this text.',
    'Kết nối OpenAI API': 'Connect OpenAI API',
    'Không bắt buộc. Chỉ văn bản bạn chủ động gửi mới được chuyển đến OpenAI và có thể tính phí API.': 'Optional. Only text you explicitly send goes to OpenAI and API charges may apply.',
    'API key OpenAI của bạn': 'Your OpenAI API key',
    'Kiểm tra và kết nối': 'Test and connect',
    'Ngắt kết nối': 'Disconnect',
    'Chưa kết nối. API key chỉ dùng trong lần mở app này.': 'Not connected. Your API key is used for this session only.',
    'Đang kiểm tra kết nối OpenAI…': 'Checking the OpenAI connection…',
    'Đã kết nối cho lần mở app này.': 'Connected for this session.',
    'Ghi nhớ API key trên máy này': 'Remember API key on this PC',
    'Lưu trong Windows Credential Manager. Bỏ chọn để xóa khóa đã lưu.': 'Save in Windows Credential Manager. Uncheck to remove the saved key.',
    'Không đọc được API key đã lưu từ Windows Credential Manager.': 'Could not load the saved API key from Windows Credential Manager.',
    'Đã nạp API key từ Windows Credential Manager.': 'Loaded the API key from Windows Credential Manager.',
    'Không lưu được API key vào Windows Credential Manager. Khóa đang dùng vẫn ở trong phiên này.': 'Could not save the API key in Windows Credential Manager. It is still available for this session.',
    'Đã kết nối và lưu API key trên máy này.': 'Connected and saved the API key on this PC.',
    'Chưa xóa được API key đã lưu trong Windows Credential Manager.': 'Could not remove the API key from Windows Credential Manager.',
    'Đã xóa API key đã lưu. Khóa đang dùng chỉ còn hiệu lực trong phiên này.': 'Removed the saved API key. The current key is still available for this session.',
    'Đã xóa API key đã lưu.': 'Removed the saved API key.',
    'Đã ngắt kết nối phiên này. Bỏ chọn Ghi nhớ để xóa API key đã lưu.': 'Disconnected for this session. Uncheck Remember to remove the saved API key.',
    'Nhập API key OpenAI hợp lệ.': 'Enter a valid OpenAI API key.',
    'API key OpenAI không hợp lệ hoặc đã bị thu hồi.': 'The OpenAI API key is invalid or has been revoked.',
    'API key OpenAI chưa có quyền thực hiện thao tác này.': 'The OpenAI API key does not have permission for this action.',
    'Dự án OpenAI chưa có quyền dùng mô hình dịch.': 'The OpenAI project cannot access the translation model.',
    'OpenAI đã giới hạn yêu cầu. Kiểm tra hạn mức và thanh toán của dự án.': 'OpenAI limited this request. Check project quotas and billing.',
    'OpenAI không hoàn tất được yêu cầu.': 'OpenAI could not complete the request.',
    'Không kết nối được với OpenAI. Kiểm tra Internet rồi thử lại.': 'Could not reach OpenAI. Check your internet connection and try again.',
    'Không thể xác minh kết nối OpenAI.': 'Could not verify the OpenAI connection.',
    'OpenAI chưa trả về bản dịch hoàn chỉnh.': 'OpenAI did not return a complete translation.',
    'Phụ đề nổi': 'Floating captions',
    'Phụ đề cuộc họp': 'Meeting captions',
    'Mới nhất': 'Latest',
    'Lên vài đoạn phụ đề': 'Scroll up a few captions',
    'Về phụ đề mới nhất và tiếp tục tự cuộn': 'Jump to the latest caption and resume auto-scroll',
    'Cách diễn đạt': 'Alternatives',
    'Chọn một cách dịch khác cho cả câu.': 'Choose another translation for the whole sentence.',
    'Bấm một từ hoặc bôi đen một cụm từ để xem cách diễn đạt khác.': 'Click a word or select a phrase for alternatives.',
    'Đã đổi cách diễn đạt': 'Alternative applied',
    'Dịch qua OpenAI': 'Translate with OpenAI',
    'Gửi văn bản đang nhập đến OpenAI để dịch. Có thể tính phí API.': 'Send the current text to OpenAI for translation. API charges may apply.',
    'Đang dịch qua OpenAI…': 'Translating with OpenAI…',
    'Đã dịch qua OpenAI': 'Translated with OpenAI',
    'Gợi ý trả lời bằng tiếng Anh': 'Suggested replies in English',
    'Sao chép câu trả lời': 'Copy reply',
    'Hỏi lại': 'Ask to repeat', 'Đồng ý': 'Agree', 'Đồng ý có điều kiện': 'Agree with a condition',
    'Nếu đã làm': 'If already done', 'Nếu chưa làm': 'If not done yet',
    'Nếu đã sẵn sàng': 'If ready', 'Nếu chưa sẵn sàng': 'If not ready yet',
    'Kiểm tra rồi phản hồi': 'Check and follow up',
    'Đề xuất': 'Suggest an approach', 'Cần thêm thông tin': 'Need more information',
    'Nhận xét': 'Give feedback', 'Hỏi thêm': 'Ask a follow-up', 'Ước lượng': 'Estimate', 'Làm rõ': 'Clarify',
    'Đề xuất xử lý': 'Suggest a fix', 'Cập nhật': 'Give an update', 'Nhận xử lý': 'Offer to investigate',
    'Đang nạp nhận dạng tiếng Anh trên CPU…': 'Loading English speech recognition on the CPU…',
    'Đang nạp bộ dịch Anh → Việt…': 'Loading the English-to-Vietnamese translator…',
    'Thiết bị đã ngắt kết nối. Chọn lại thiết bị và bắt đầu lại.': 'The device disconnected. Select a device in Settings and restart translation.',
    'Thiết bị âm thanh bị tràn bộ đệm; có thể mất một đoạn tiếng': 'The audio buffer overflowed. Some audio may have been lost.',
    'Không thể đọc âm thanh từ thiết bị đã chọn': 'Could not read audio from the selected device',
    'Quá tải: bỏ lỡ {seconds} giây âm thanh. Đóng bớt ứng dụng nặng rồi thử chế độ Nhanh.': 'Overloaded: {seconds} seconds of audio missed. Close demanding apps and try Fast mode.',
    'Thiếu mô hình {name} trong thư mục models của ClearBridge.': 'Model {name} is missing from the ClearBridge models folder.',
    'Thiếu mô hình {name}. Giữ thư mục models cạnh ClearBridge.exe.': 'Model {name} is missing. Keep the models folder next to ClearBridge.exe.',
    'Hãy chọn định dạng TXT, MD hoặc DOCX': 'Choose TXT, MD, or DOCX.',
    'File quá lớn. Hãy chia thành các file nhỏ hơn 10 MB.': 'The file is too large. Split it into files under 10 MB.',
    'Chỉ chuyển đổi từ file TXT hoặc MD': 'Choose a TXT or MD file.',
    'Chọn một file DOCX mới để giữ nguyên bản gốc': 'Choose a new DOCX file to keep the original.',
    'Không đọc được mã hóa của file. Hãy lưu lại file bằng UTF-8 rồi thử lại để giữ nguyên dấu tiếng Việt.': 'Could not read the file encoding. Save it as UTF-8 and try again to preserve Vietnamese accents.',
    'Chưa có nội dung để tạo bản nháp': 'There is no transcript to save as a draft.',
    'Chưa có nội dung để giữ bản tạm': 'There is no draft to keep.',
    'Chỉ có thể đưa bản nháp của ClearBridge vào Thùng rác': 'Only ClearBridge drafts can be moved to the Recycle Bin.',
    'Không tìm thấy file bản nháp hợp lệ': 'Could not find a valid draft file.',
    'Windows chưa chuyển được bản nháp vào Thùng rác; file vẫn được giữ nguyên': 'Windows could not move the draft to the Recycle Bin. The file is still available.',
}


def text(source, **values):
    translated = ENGLISH.get(source, source) if language == 'en' else source
    for key in values.keys() & {'error', 'message'}:
        values[key] = message(str(values[key]))
    return translated.format(**values) if values else translated


def message(source):
    """Translate errors produced by the offline workers, preserving raw OS details."""
    for pattern, key in (
        (r'^Quá tải: bỏ lỡ ([\d.]+) giây âm thanh\.', 'Quá tải: bỏ lỡ {seconds} giây âm thanh. Đóng bớt ứng dụng nặng rồi thử chế độ Nhanh.'),
        (r'^Thiếu mô hình (\S+) trong thư mục models', 'Thiếu mô hình {name} trong thư mục models của ClearBridge.'),
        (r'^Thiếu mô hình (\S+)\. Giữ thư mục models', 'Thiếu mô hình {name}. Giữ thư mục models cạnh ClearBridge.exe.'),
    ):
        match = re.search(pattern, source)
        if match:
            return text(key, seconds=match[1], name=match[1])
    return text(source)


def set_text(widget, source, **values):
    widget._localized_text = (source, values)
    widget.setText(text(source, **values) if values else message(source))


def refresh(root):
    """Capture static UI strings on first use and refresh the same widget tree."""
    from PyQt5.QtWidgets import QAbstractButton, QComboBox, QGroupBox, QLabel, QSpinBox, QWidget
    for widget in (root, *root.findChildren(QWidget)):
        if not hasattr(widget, '_static_ui_copy'):
            fields = [('windowTitle', 'setWindowTitle'), ('toolTip', 'setToolTip'),
                      ('accessibleName', 'setAccessibleName'), ('placeholderText', 'setPlaceholderText')]
            if isinstance(widget, QSpinBox):
                fields.append(('suffix', 'setSuffix'))
            if isinstance(widget, QGroupBox):
                fields.append(('title', 'setTitle'))
            if isinstance(widget, (QLabel, QAbstractButton)):
                fields.append(('text', 'setText'))
            widget._static_ui_copy = [(setter, source) for getter, setter in fields
                                      if hasattr(widget, getter) and (source := getattr(widget, getter)()) in ENGLISH]
            if isinstance(widget, QComboBox):
                if not hasattr(widget, '_combo_ui_copy'):
                    widget._combo_ui_copy = [(i, widget.itemText(i)) for i in range(widget.count())
                                             if widget.itemText(i) in ENGLISH]
        for setter, source in widget._static_ui_copy:
            if setter != 'setText' or not hasattr(widget, '_localized_text'):
                getattr(widget, setter)(text(source))
        for i, source in getattr(widget, '_combo_ui_copy', ()):
            widget.setItemText(i, text(source))
        if hasattr(widget, '_localized_text'):
            source, values = widget._localized_text
            widget.setText(text(source, **values) if values else message(source))
