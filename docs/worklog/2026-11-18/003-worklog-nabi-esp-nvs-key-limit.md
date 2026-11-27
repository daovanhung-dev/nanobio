Commit de xuat: docs(worklog): ghi nhan sua loi gioi han ten khoa nvs

# Worklog — Sửa lỗi tên khóa NVS khi cấu hình Nabi ESP

## Thời gian

- Ngày: 2026-11-18
- Bắt đầu: Khoảng 11:40 +07
- Kết thúc: 12:04 +07
- Timezone: Asia/Bangkok

## Phạm vi

- Loại task: Đọc trạng thái app, truy nguyên lỗi provisioning và sửa firmware.
- Module chính: `NABI_ESP_ASSISTANT`, ESP-IDF NVS và local Wi-Fi provisioning.
- Yêu cầu gốc: Màn thiết lập báo ESP không lưu được cấu hình sau khi gửi Wi-Fi.

## Đã làm

- Kiểm tra app Android hiện đang mở ở màn Nabi ESP, hiện lỗi cấu hình và chưa có thiết bị liên kết. Không ghi lại dữ liệu Wi-Fi/account đã hiện trên màn hình.
- Đọc `NVS_KEY_NAME_MAX_SIZE` trong ESP-IDF 6.1: 16 byte gồm NUL, tương đương tối đa 15 ký tự. Firmware trước đó dùng `account_password` (16) và `provision_pending` (17); lệnh ghi account chắc chắn bị từ chối ở khóa đầu tiên và trả `nvs_write_failed`, trước khi lưu Wi-Fi.
- Đổi hai khóa NVS nội bộ sang `account_pw` và `prov_pending`, cập nhật các đường đọc/ghi, giữ nguyên trường JSON và thêm `static_assert` theo giới hạn SDK.
- Build cloud firmware OSTB 3ST thành công. Sau khi người dùng cắm lại board, xác nhận ESP32-S3/16 MB, đọc partition table và OTA metadata; sequence `1` chọn OTA0.
- Nạp riêng app image vào OTA0 tại `0x20000`; esptool xác minh hash. OTA metadata trước/sau không đổi; boot monitor xác nhận app và AP setup.
- Gỡ ACL serial tạm thời; không dump/ghi NVS hoặc ghi partition khác. Điện thoại không còn kết nối ADB trong khi ESP dùng USB, nên chưa gửi lại cấu hình từ app.
- Firmware đã nạp `build/nabi.bin`: 2.762.128 byte, SHA-256 `ea4e64fdb7269e43d8c9dff1bf907026aa082077f625e089cdf9226ed226efa8`.

## File code/docs đã sửa

- `iot/nabi-esp32/main/nabi_esp_provisioning.cc` — dùng tên khóa NVS hợp lệ ở provision, startup và auth; thêm compile-time length checks.
- `docs/fixbug/nabi-esp-provision-reset/001-fixbug-nabi-esp-provision-reset.md` — ghi nhận root cause chính xác và trạng thái triển khai mới.
- `docs/features/nabi_esp_assistant/001-feature-nabi-esp-assistant.md` — cập nhật trạng thái app/firmware và acceptance còn lại.
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md` — phân biệt image đang nạp với candidate mới.
- `docs/worklog/2026-11-18/003-worklog-nabi-esp-nvs-key-limit.md` — nhật ký sửa lỗi.

## Tài liệu liên quan

- ESP-IDF 6.1: `components/nvs_flash/include/nvs.h`, giới hạn `NVS_KEY_NAME_MAX_SIZE`.
- `docs/fixbug/nabi-esp-provision-reset/001-fixbug-nabi-esp-provision-reset.md`
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md`

## Commands

- ESP-IDF 6.1 build `ostb/ostb-nabi-3st`, cloud config, `vi-VN`: PASS — app binary 2.762.128 byte, SHA-256 `ea4e64fdb7269e43d8c9dff1bf907026aa082077f625e089cdf9226ed226efa8`.
- `clang-format --dry-run --Werror` trên `nabi_esp_provisioning.cc`: PASS.
- `git diff --check`: PASS.
- esptool chip/flash ID và live partition/OTA metadata read: PASS — OTA0 tại `0x20000`, sequence `1`; không đọc NVS.
- esptool app-only write/hash verify tại `0x20000`: PASS — chỉ OTA0 được ghi.
- Boot monitor: PASS — app và AP setup marker xuất hiện; OTA metadata trước/sau khớp.
- Phone-to-ESP acceptance sau flash: CHƯA CHẠY — điện thoại không còn kết nối ADB; chờ người dùng gửi lại cấu hình.
- ACL serial tạm: ĐÃ GỠ — xác nhận ACL user không còn trên `/dev/ttyACM0`.

## Lỗi/Rủi ro

- Đã sửa và cài: các khóa account/pending hợp lệ theo giới hạn NVS; compile-time assertions ngăn tái diễn; firmware mới đã boot tới AP.
- Chưa hoàn tất: chưa xác nhận trực tiếp POST thành công, Wi-Fi persistence, device-login hay voice-ready sau sửa.
- Cần kiểm tra tiếp: gửi lại cấu hình từ app và xác nhận `/nabi/status` đạt `voice_ready`; không dump NVS.

## Tỷ lệ hoàn thành

- Hoàn thành: xác định lỗi, sửa source, build, flash OTA0, xác minh hash/boot/AP và cập nhật tài liệu.
- Đang dở: kiểm tra provisioning, device-login và voice trên điện thoại sau flash.

## Tu danh gia va toi uu phien sau

- Chất lượng đầu ra: tốt — root cause được xác nhận trực tiếp bằng giới hạn SDK và thứ tự thao tác NVS; source có compile-time guard.
- Mức độ hoàn thành task: source/build/flash/boot xong; phone-to-voice E2E còn chờ điện thoại.
- Bằng chứng kiểm chứng: header ESP-IDF, code path ghi NVS, ESP-IDF build, esptool hash verify, OTA metadata trước/sau và boot monitor.
- Điểm tốn token/chưa tối ưu: app gộp hai mã lỗi NVS thành một thông báo, còn endpoint/log firmware chưa lấy được qua thiết bị trong lượt này.
- Cách tối ưu cho phiên sau: kết nối lại điện thoại, gửi cấu hình một lần và theo dõi tới `voice_ready`.
- Task-skill cần đọc lần sau: `.codex/task-skills/bugfix.md`
