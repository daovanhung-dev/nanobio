# Kiểm thử transcript trên màn hình Nabi ESP

## Kiểm thử tự động

| Kiểm tra | Kết quả | Ghi chú |
| --- | --- | --- |
| `uv run pytest tests/test_iot_api.py` | PASS | 11 test; bao gồm transcript đến trước lỗi TTS |
| Ruff check và format check | PASS | Backend voice source và API test |
| Mypy | PASS | 106 source files |
| `test_stt_display_contract.py` | PASS | ESP giữ đường hiển thị transcript và không log nội dung |
| `test_auto_listen_vad_stop.py` | PASS | 3 kiểm tra VAD / auto-stop |
| `git diff --check` | PASS | Không có lỗi whitespace |

## Build, backend và thiết bị

- ESP-IDF 6.1 build target OSTB Nabi 3ST thành công. App image: 2.763.952 byte, SHA-256 `250071574f7dd22730303bb9d9d4c8c8e88ab2764350921d822eb358abe79916`.
- `app-flash` nạp riêng image vào OTA0 tại `0x20000`; esptool xác minh dữ liệu. Không ghi partition table, OTA metadata, NVS hoặc assets.
- Backend deploy hoàn tất, service active và `/health/ready` trả `ready`. Bản trước được lưu tại `/var/backups/nanobio/nabi-iot-voice-before-20261118-v4.py` để rollback.

## Nghiệm thu còn chờ

Chưa nhận được một lượt nói sau lần nạp này để xác nhận trực tiếp bong bóng người dùng trên LCD. Khi nghiệm thu, nhấn Boot, nói một câu ngắn, đợi ESP dừng thu; transcript phải hiện trước phản hồi AI. Serial monitoring đã được lọc để không ghi nội dung lời nói.
