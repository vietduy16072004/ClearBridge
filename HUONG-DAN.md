# Hướng dẫn sử dụng ClearBridge

1. Tải `ClearBridge-0.1.5-windows-x64.zip` từ [GitHub Releases](https://github.com/vietduy16072004/ClearBridge/releases/latest). Mã nguồn và `SHA256SUMS.txt` là tùy chọn.
2. Giải nén toàn bộ file ZIP và mở `ClearBridge.exe`. Giữ hai thư mục `_internal` và `models` cạnh file chạy. Gói tải đã có sẵn mô hình offline.
3. Bấm bánh răng để vào **Cài đặt**, chọn đúng loa hoặc tai nghe đang phát âm thanh cuộc họp rồi bấm **Bắt đầu dịch**.

Ứng dụng dành cho Windows 10/11 x64, cần [Microsoft Visual C++ Redistributable x64](https://aka.ms/vc14/vc_redist.x64.exe). Nếu muốn để ClearBridge trên các cửa sổ Teams hoặc trình duyệt, bấm nút ghim cạnh bánh răng. Nút **Phụ đề nổi** trên thanh đầu cửa sổ mở lịch sử phụ đề song ngữ trong một cửa sổ riêng.

Khung **Dịch văn bản** dịch tiếng Việt sang tiếng Anh. Chọn từ hoặc cụm từ trong bản dịch để xem cách diễn đạt khác. Nút × xóa cả nội dung nhập và bản dịch. Dùng **Ẩn khung dịch** để mở rộng vùng phụ đề. Trong Cài đặt, bạn có thể đổi giao diện Việt/Anh, nhập tên riêng theo từng dòng hoặc ngăn bằng dấu phẩy, chỉnh độ nhạy với giọng nhỏ hoặc đổi thời gian tự lưu từ 1 đến 60 phút.

Phụ đề mới nhất được tô nổi và tự cuộn vào vùng đọc. Bấm ↑ để xem các câu trước và ↓ để trở lại câu mới nhất. Bấm **Gợi ý trả lời** để đọc câu tiếng Anh trước khi chọn sao chép. Sau khi dừng, bạn có thể giữ bản tạm hoặc đưa file tự lưu vào Thùng rác. Bản tạm bạn tạo thủ công vẫn được giữ. Bạn có thể lưu phụ đề ra TXT, Markdown hoặc Word.

## Kết nối OpenAI API tùy chọn

Mặc định, dịch cuộc họp và dịch văn bản đều chạy offline. Nếu muốn dịch văn bản qua OpenAI, vào **Cài đặt → Kết nối OpenAI API**, nhập [API key OpenAI Platform](https://platform.openai.com/api-keys) của bạn và bấm **Kiểm tra và kết nối**. Khóa mặc định chỉ giữ trong phiên đang mở. Bật **Ghi nhớ API key trên máy này** để lưu khóa trong Windows Credential Manager của bạn. Bỏ chọn để xóa khóa đã lưu.

Chỉ khi bấm **Dịch qua OpenAI**, app mới gửi nội dung trong ô nhập tiếng Việt đến OpenAI. Tính năng này cần Internet và phí API được tính vào dự án của bạn nếu có. Phụ đề cuộc họp vẫn xử lý trên máy. Dùng **Ngắt kết nối** để bỏ khóa khỏi phiên hiện tại.

Tệp cài đặt và bản nháp nằm trong `%LOCALAPPDATA%\ClearBridge`. Bạn chọn nơi lưu bản xuất. Ứng dụng không lưu file ghi âm.
