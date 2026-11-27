# Worklog - Hiện transcript người dùng ngay trên Nabi ESP

## Thời gian

- Ngày: 2026-11-18
- Múi giờ: Asia/Bangkok

## Phạm vi

- Loại task: bugfix backend/firmware, test, build và nạp firmware.
- Yêu cầu: sau khi nói xong, ESP hiển thị nội dung người dùng nói; build và chạy firmware trên board đang cắm.

## Đã làm

- Xác nhận firmware đã có handler `type=stt` để hiển thị bong bóng người dùng.
- Xác định backend đợi đến sau TTS mới gửi `stt`, khiến transcript mất khỏi màn hình nếu bước sau STT chậm hoặc lỗi.
- Chuyển thời điểm gửi `stt` lên ngay sau nhận diện; thêm regression test cho thứ tự message và trường hợp TTS lỗi.
- Bỏ log serial chứa transcript, giữ hiển thị nội dung trên LCD.
- Deploy backend có backup rollback; service active và health ready.
- Build firmware ESP32-S3 OSTB 3ST và nạp riêng app vào OTA0.

## File code và tài liệu

- `backend/src/nanobio_backend/modules/iot/voice.py` - gửi transcript trước các bước AI/TTS.
- `backend/tests/test_iot_api.py` - regression test thứ tự STT và lỗi TTS.
- `iot/nabi-esp32/main/application.cc` - hiển thị transcript, không ghi nó ra serial.
- `iot/nabi-esp32/scripts/tests/test_stt_display_contract.py` - kiểm tra contract hiển thị và log an toàn.
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md` - cập nhật artifact đã nạp.

## Kiểm tra

- `uv run pytest tests/test_iot_api.py`: PASS, 11 test.
- Ruff check/format và Mypy backend: PASS.
- `python3 iot/nabi-esp32/scripts/tests/test_stt_display_contract.py`: PASS, 2 test.
- `python3 iot/nabi-esp32/scripts/tests/test_auto_listen_vad_stop.py`: PASS, 3 test.
- ESP-IDF build: PASS; app image 2.763.952 byte, SHA-256 `250071574f7dd22730303bb9d9d4c8c8e88ab2764350921d822eb358abe79916`.
- `python3 "$IDF_PATH/tools/idf.py" -p /dev/ttyACM0 app-flash`: PASS; app-only OTA0 `0x20000`, esptool hash verification PASS.
- Backend deploy: PASS; `/health/ready` ready; rollback source `/var/backups/nanobio/nabi-iot-voice-before-20261118-v4.py`.
- Kiểm tra LCD với câu nói mới: PENDING người dùng; không suy diễn kết quả màn hình từ log serial.

## Tự đánh giá

- Nguyên nhân và sửa đổi đã được xác nhận bằng backend WebSocket regression test.
- Build, nạp app-only và backend readiness đã được xác minh.
- Còn thiếu xác nhận vật lý rằng transcript mới đã hiện trên LCD; log không thu nội dung lời nói.
