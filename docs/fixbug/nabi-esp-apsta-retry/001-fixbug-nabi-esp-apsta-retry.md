Commit de xuat: fix(iot): retry Nabi ESP32 cloud Wi-Fi association

# Fixbug - Nabi ESP không kết nối được Wi-Fi nhà sau khi nhận cấu hình

## Triệu chứng

- Điện thoại kết nối được AP của Nabi ESP và gửi cấu hình.
- GET `/nabi/status` trên thiết bị đang cắm trả `setup_state=failed` và `error_code=wifi_connect_timeout` (contract 4, protocol 3).
- Bằng chứng cho thấy yêu cầu cấu hình đã qua bước nhận dữ liệu; lỗi xảy ra khi ESP kết nối vào Wi-Fi nhà.

## Nhận định

Nabi giữ AP cấu hình hoạt động trong lúc STA kết nối Wi-Fi nhà (AP+STA dùng chung radio). Việc đổi kênh theo router có thể làm lần liên kết đầu bị ngắt; đường AP+STA trước đây chủ yếu dựa vào các lần retry tức thời của Wi-Fi driver. Đây là cơ chế có khả năng gây lỗi, chưa được xác nhận bằng log serial trên thiết bị.

## Thay đổi

- Giới hạn AP+STA ở một lần retry tức thời của driver, sau đó hẹn một lần retry có độ trễ 3 giây.
- Nếu lần retry trễ vẫn thất bại, tiếp tục dùng scan/backoff hiện có.
- Hủy/reset timer khi đã nhận IP, dừng station hoặc chuyển sang AP ứng viên khác.
- Thêm host regression tests cho retry có giới hạn, giới hạn retry của driver và cleanup timer.

## Kiểm chứng

- Host suite firmware: 143 test chạy, 1 test skip do thiếu dependency C++23/mbedTLS/cJSON.
- Test AP+STA tập trung: 6 test đạt.
- Build profile `ostb/ostb-nabi-3st`, cấu hình `config.cloud-ai.json`, ESP-IDF 6.1: đạt. `nabi.bin` 2,795,376 byte; app partition live `0x460000` (4,587,520 byte).
- Đã đọc live partition table và OTA metadata: sequence 1 có CRC hợp lệ, chọn `ota_0` tại `0x20000`; ghi app-only OTA0 thành công, esptool xác minh hash. Không ghi NVS, OTA metadata, partition table hoặc assets.
- Log boot sau flash xác nhận station kết nối Wi-Fi và nhận IP. Lần boot này khởi động station từ cấu hình đã lưu, nên chưa kiểm tra nhánh AP+STA retry bằng cách gửi cấu hình mới.
- Điện thoại rời AP setup sau khi ESP vào Wi-Fi nhà; `/nabi/status` không truy cập được qua địa chỉ LAN. Chưa xác nhận `setup_state=ready` sau lần gửi cấu hình mới. Không có ảnh LCD ESP trong phiên này.

## Giới hạn

Thay đổi đã compile, qua host tests và được nạp lên ESP. Cần giữ nút BOOT để mở lại AP cấu hình, gửi cấu hình từ ứng dụng, rồi xác nhận `setup_state=ready` để nghiệm thu nhánh AP+STA. Log boot cũng báo thiếu model partition; chưa điều tra vì ngoài phạm vi lỗi Wi-Fi.
