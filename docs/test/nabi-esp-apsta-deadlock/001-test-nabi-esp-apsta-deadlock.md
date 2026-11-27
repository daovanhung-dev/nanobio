Commit de xuat: test(iot): ghi nhận xác minh fix provisioning AP+STA

# Kết quả kiểm thử Nabi ESP AP+STA

## Môi trường

- Board: OSTB Nabi 3ST, ESP32-S3, ESP-IDF 6.1.
- App Android 2.0.0 từng kết nối với AP của ESP; trước sửa, UI timeout và endpoint trạng thái trả `connecting_wifi`.
- Firmware mới build cho `ostb/ostb-nabi-3st`, locale `vi-VN`.

## Kiểm thử tự động

| Kiểm tra | Kết quả | Ghi chú |
| --- | --- | --- |
| `python3 -m unittest scripts.tests.test_wifi_manager_apsta_locking` | PASS | 3 kiểm tra thứ tự unlock, callback AP+STA và ngăn scan lặp |
| `flutter test test/app_versions/v1/features/nabi_esp_assistant/nabi_esp_setup_status_poller_test.dart` | PASS | 3 test status/poller |
| `git diff --check` | PASS | Không có whitespace error |
| Build OSTB bằng `scripts/build.py` | PASS | ESP-IDF 6.1; có warning Kconfig upstream và component include của IDF |

## Kiểm tra thiết bị và server

- `app-flash` chỉ ghi app partition OTA0 tại `0x20000`; ghi 2.762.400 byte và esptool xác minh hash `91e8770458488c2177a28c2d694c9be8f0b2f56b8baafb64ab56775b8f77539d`.
- NVS, OTA metadata, partition table, bootloader và assets không bị ghi/xóa.
- Log nối tiếp sau nạp xác nhận ESP kết nối Wi‑Fi và credentials được server chấp nhận. Lần WSS đầu thất bại; sau reboot, log xác nhận cloud WebSocket voice sẵn sàng.
- `/health/ready` trả HTTP 200; `nanobio-backend`, `nanobio-iot-speech-worker` và `ollama` đều active.

## Giới hạn

ADB điện thoại không còn kết nối sau khi nạp; vì vậy chưa xác nhận lại spinner trên màn hình app. Không thực hiện cuộc hội thoại âm thanh thực tế qua mic/loa. WSS-ready chỉ xác nhận handshake và kênh voice đã mở, chưa chứng minh STT → AI → TTS hoàn chỉnh.
