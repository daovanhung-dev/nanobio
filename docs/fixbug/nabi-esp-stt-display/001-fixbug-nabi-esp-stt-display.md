# Sửa lỗi transcript người dùng không hiện ngay trên ESP

## Triệu chứng

Sau khi nói xong, màn hình ESP không hiện câu người dùng nói, nhất là khi dịch vụ AI hoặc TTS mất thời gian hay lỗi.

## Nguyên nhân

Firmware đã nhận thông điệp `stt` và tạo bong bóng người dùng. Backend chỉ gửi `stt` sau khi AI tạo câu trả lời và TTS tạo xong audio; nếu một bước sau STT lỗi thì firmware không nhận được transcript.

## Sửa đổi

- Backend gửi `type=stt` ngay sau khi nhận diện được câu nói, trước giới hạn lượt, xử lý AI và tạo TTS. Giao thức WebSocket hiện tại được giữ nguyên.
- ESP tiếp tục đưa transcript vào bong bóng người dùng và không ghi nội dung transcript ra serial log.
- Giữ transcript trong bộ nhớ phiên; không thêm ghi transcript vào cơ sở dữ liệu.

## Kết quả xác minh

- WebSocket regression test xác nhận transcript được gửi trước TTS; khi TTS trả HTTP 422, ESP vẫn nhận transcript trước thông báo lỗi.
- Backend test, Ruff, format, Mypy và kiểm tra cấu trúc firmware đều đạt.
- Firmware OSTB 3ST build thành công và được nạp riêng vào OTA0; esptool xác minh dữ liệu. Backend đã deploy và `/health/ready` trả `ready`.
- Kiểm tra trực tiếp màn hình sau một lượt nói mới đang chờ người dùng xác nhận.
