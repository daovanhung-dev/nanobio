Commit de xuat: docs(worklog): ghi nhận fix deadlock provisioning ESP Nabi

# Worklog - Fix deadlock AP+STA khi cấu hình Nabi ESP

## Thoi gian

- Ngay: 2026-11-18
- Bat dau: khoảng 12:58
- Ket thuc: 13:25
- Timezone: Asia/Bangkok

## Pham vi

- Loai task: bugfix firmware, build/flash và kiểm chứng thiết bị
- Module chinh: Nabi ESP32 provisioning / Wi‑Fi manager
- Yeu cau goc: tái hiện và sửa app quay vòng khi ESP nhận Wi‑Fi và thông tin tài khoản; mục tiêu ESP đăng nhập server và mở dịch vụ AI voice.

## Da lam

- Tái hiện trạng thái: app timeout; ESP `/nabi/status` vẫn `connecting_wifi`.
- Xác định deadlock do callback scan AP+STA gọi lại `WifiManager::NotifyEvent()` khi mutex còn khóa.
- Dời callback ra sau điểm unlock; giữ AP+STA scan và chặn scan/callback lặp từ `STA_START`.
- Thêm ba regression checks cho luồng khóa/callback.
- Build và nạp app image mới vào OTA0 tại `0x20000`; không xóa/ghi NVS.
- Log sau nạp xác nhận Wi‑Fi và server login; sau reboot xác nhận WSS voice sẵn sàng.
- Cập nhật hồ sơ thiết bị và tài liệu fixbug/test.
- Gỡ ACL serial tạm sau khi kiểm tra.

## File code/docs da sua

- `iot/nabi-esp32/third_party/esp-wifi-connect/wifi_manager.cc` - dispatch scan callback sau khi nhả mutex.
- `iot/nabi-esp32/third_party/esp-wifi-connect/wifi_station.cc` và `include/wifi_station.h` - bỏ callback scan đồng bộ ở AP+STA và tránh scan trùng.
- `iot/nabi-esp32/scripts/tests/test_wifi_manager_apsta_locking.py` - regression checks.
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md` - trạng thái thiết bị sau build/nạp.
- `docs/fixbug/nabi-esp-apsta-deadlock/001-fixbug-nabi-esp-apsta-deadlock.md` - nguyên nhân và sửa đổi.
- `docs/test/nabi-esp-apsta-deadlock/001-test-nabi-esp-apsta-deadlock.md` - kết quả xác minh.

## Tai lieu lien quan

- `.codex/workflows/bugfix.md`
- `.codex/DOCS_WORKFLOW.md`
- `iot/nabi-esp32/AGENTS.md`

## Commands

- `python3 -m unittest scripts.tests.test_wifi_manager_apsta_locking`: PASS - 3 test.
- `flutter test test/app_versions/v1/features/nabi_esp_assistant/nabi_esp_setup_status_poller_test.dart`: PASS - 3 test.
- `python3 scripts/build.py ostb/ostb-nabi-3st --config config.cloud-ai.json --language vi-VN`: PASS - ESP-IDF 6.1; có warning Kconfig/component include từ dependency/IDF.
- `python3 "$IDF_PATH/tools/idf.py" -p /dev/ttyACM0 app-flash`: PASS - ghi riêng app OTA0; esptool xác minh hash.
- `idf.py -p /dev/ttyACM0 app-flash`: lần đầu FAIL trước khi flash do đường dẫn Python của môi trường không khớp; chạy lại bằng Python môi trường ESP-IDF và thành công.
- Serial safe-filter: PASS - sau reboot ESP kết nối Wi‑Fi, đăng nhập server và mở WSS voice.
- `curl https://nanobio.s2w.click/health/ready`: PASS - HTTP 200, status ready.
- `git diff --check`: PASS.
- Hội thoại mic/loa: SKIPPED - chưa có tương tác âm thanh vật lý; điện thoại rời ADB sau khi nạp.
- `.codex/tools/update_worklog_learning.ps1`: không khả dụng vì host không có `powershell`/`pwsh`; chạy lệnh Python tương đương `python3 .codex/tools/update_worklog_learning.py --write`: PASS.

## Loi/Rui ro

- Da fix: deadlock AP+STA khiến ESP giữ `connecting_wifi`; firmware mới đã kết nối Wi‑Fi, xác thực server và mở được WebSocket voice sau reboot.
- Chua fix: lần WSS đầu tiên sau nạp bị HTTP 403; lần reboot kế tiếp thành công. Chưa xác định lý do lần từ chối đầu.
- Can kiem tra tiep: xác nhận app kết thúc spinner trên điện thoại và thử một lượt STT → AI → TTS thật.
- Không dump/backup NVS; không đưa SSID, mật khẩu hoặc token vào worklog.

## Ty le hoan thanh

- Hoan thanh: sửa deadlock, test, build, app-only flash, xác nhận Wi‑Fi/server login/WSS-ready.
- Dang do: app UI sau nạp và lượt hội thoại audio end-to-end.

## Tu danh gia va toi uu phien sau

- Chat luong dau ra: tot - đã tìm nguyên nhân từ trạng thái live, thêm regression checks, build và xác minh trên board.
- Muc do hoan thanh task: phần provisioning/server voice channel đã xác nhận; audio end-to-end còn chờ kiểm tra vật lý.
- Bang chung kiem chung: 3 test hồi quy và 3 test poller pass; app build/flash hash pass; log ESP cho biết Wi‑Fi/server/WSS-ready; backend readiness 200.
- Diem ton token/chua toi uu: phải đọc nhiều log/SSH để phân biệt WSS 403 đầu tiên với lỗi deadlock đã sửa.
- Cach toi uu cho phien sau: thêm metric/log reason code không chứa credential cho WSS handshake và dùng màn hình app/poller khi ADB khả dụng.
- Task-skill can doc lan sau: `.codex/task-skills/bugfix.md`
