Commit de xuat: docs(worklog): ghi nhan sua loi nabi esp provision reset

# Worklog — Sửa luồng lưu Wi-Fi và provisioning Nabi ESP

## Thời gian

- Ngày: 2026-11-18
- Bắt đầu: Không ghi nhận chính xác; tiếp nối phiên triển khai trước
- Kết thúc: 11:18 +07
- Timezone: Asia/Bangkok

## Phạm vi

- Loại task: Bug fix firmware/app, build và nạp firmware vào board OSTB 3ST.
- Module chính: `NABI_ESP_ASSISTANT`, local AP provisioning và Wi-Fi STA.
- Yêu cầu gốc: Sau khi app gửi Wi-Fi nhà, ESP không lưu được cấu hình và phát AP trở lại.

## Đã làm

- Firmware kiểm tra lỗi ghi/commit NVS, lưu thay thế Wi-Fi credential, đọc lại để xác nhận và trả mã lỗi an toàn.
- Giữ AP trong khi ESP thử nối STA; Wi-Fi/auth/voice failure được biểu diễn qua `/nabi/status`; chỉ đóng AP sau khi voice channel sẵn sàng.
- App tiếp tục theo dõi status local sau khi ESP nhận cấu hình, retry lỗi mạng tạm thời và báo thành công khi firmware xác nhận `voice_ready`.
- Build ESP-IDF cloud image và Flutter Android debug APK; nạp app image vào OTA0. Không cài APK theo kế hoạch người dùng tự chạy.
- Xác nhận boot/AP, hash flash và OTA metadata trước/sau. Lần reset reason 11 là hard reset USB-UART do esptool sau flash; chưa xác định nguyên nhân reset lần lỗi người dùng báo.

## File code/docs đã sửa

- `iot/nabi-esp32/main/settings.{h,cc}` — kiểm tra kết quả thao tác NVS.
- `iot/nabi-esp32/main/nabi_esp_provisioning.{h,cc}` — kiểm tra lưu credential, status endpoint, giữ AP và trạng thái auth/voice.
- `iot/nabi-esp32/main/application.cc`, `main.cc`, `main/boards/common/wifi_board.cc` — chuyển trạng thái lỗi/sẵn sàng, timeout và log reset an toàn.
- `iot/nabi-esp32/third_party/esp-wifi-connect/` — lưu/đọc lại Wi-Fi NVS và quản lý AP+STA đồng thời.
- `android/app/src/main/kotlin/com/nanobioai/app/nabi_esp/` — truyền mã lỗi từ API local sang Flutter.
- `lib/app_versions/v1/features/nabi_esp_assistant/` — poll trạng thái đến voice-ready và nội dung tiến trình.
- `test/app_versions/v1/features/nabi_esp_assistant/nabi_esp_setup_status_poller_test.dart` — kiểm tra poll đến sẵn sàng, lỗi firmware và trạng thái setup khởi động lại.
- `docs/fixbug/nabi-esp-provision-reset/001-fixbug-nabi-esp-provision-reset.md` — mô tả lỗi, thay đổi và mức xác minh.
- `docs/features/nabi_esp_assistant/001-feature-nabi-esp-assistant.md` — cập nhật luồng AP+STA/status.
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md` — cập nhật image, boot và OTA evidence.

## Tài liệu liên quan

- `.codex/domains/nabi-esp32.md`
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md`
- `docs/features/nabi_esp_assistant/001-feature-nabi-esp-assistant.md`
- `docs/fixbug/nabi-esp-provision-reset/001-fixbug-nabi-esp-provision-reset.md`

## Commands

- ESP-IDF 6.1 build `ostb/ostb-nabi-3st`, `config.cloud-ai.json`, locale `vi-VN`: PASS — image 2.762.128 byte.
- `flutter analyze` cho các đường dẫn liên quan: PASS.
- Flutter test bridge/provision status: PASS — 5 tests.
- `flutter build apk --debug`: PASS — APK được tạo, không cài lên điện thoại.
- esptool write/hash verify app image tại `0x20000`: PASS — chỉ ghi OTA0; hash `e2436a7e42b4efb021755661d07bf88aa9cc9e81055adff7ab4e0d6847259eaf`.
- Boot monitor sau flash: PASS — firmware vào local AP setup; reset reason 11 thuộc hard reset sau flash.
- Đọc OTA metadata trước/sau flash: PASS — không đổi; không dump/ghi NVS, partition table, bootloader hoặc assets.
- Phone-to-ESP provisioning và voice round trip: CHƯA CHẠY — cần người dùng chạy APK mới để xác nhận E2E.

## Lỗi/Rủi ro

- Đã sửa: đường provisioning không còn bỏ qua lỗi lưu NVS; app không coi HTTP `accepted` là kết nối hoàn tất; AP được duy trì để phục hồi/quan sát trạng thái.
- Chưa xác minh: nguyên nhân reset ban đầu, kết nối Wi-Fi nhà trên board bằng app mới, device-login và voice round trip.
- Cần kiểm tra tiếp: cài debug APK, đăng nhập khi điện thoại có Internet, cấu hình qua AP và xác nhận `voice_ready`; nếu lỗi, thu log đã loại bỏ SSID/credential/token/MAC đầy đủ.

## Tỷ lệ hoàn thành

- Hoàn thành: source fix, targeted analyze/tests, build APK/firmware, flash app-only và kiểm tra boot/AP.
- Đang dở: nghiệm thu provisioning thật từ app tới voice-ready trên điện thoại.

## Tu danh gia va toi uu phien sau

- Chất lượng đầu ra: tốt — lỗi NVS có kiểm tra rõ ràng, app nhận trạng thái thay vì suy ra thành công từ HTTP accepted; firmware đã được nạp an toàn vào app slot.
- Mức độ hoàn thành task: source và triển khai firmware hoàn tất; E2E chưa hoàn tất vì APK chưa chạy trên điện thoại.
- Bằng chứng kiểm chứng: ESP-IDF build, Flutter analyze/test/build, esptool hash verify, boot/AP, OTA metadata trước/sau không đổi.
- Điểm tốn token/chưa tối ưu: cần log tái hiện ban đầu để phân biệt reset thực với AP restart do timeout.
- Cách tối ưu cho phiên sau: chạy app/board acceptance và chỉ lấy log đã lọc thông tin mạng/credential; không build/flash lại nếu artifact chưa đổi.
- Task-skill cần đọc lần sau: `.codex/task-skills/bugfix.md`
