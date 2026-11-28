Commit de xuat: docs(worklog): ghi nhan fix Nabi ESP AP+STA retry

# Worklog - Fix Nabi ESP timeout khi kết nối Wi-Fi nhà

## Thoi gian

- Ngay: 2026-11-28
- Bat dau: Không có mốc thời gian trong phần bàn giao; tiếp nối build đang chạy.
- Ket thuc: 13:57
- Timezone: Asia/Bangkok

## Pham vi

- Loai task: bugfix
- Module chinh: Nabi ESP32 cloud provisioning, Wi-Fi AP+STA
- Yeu cau goc: Sửa lỗi gửi cấu hình cho Nabi ESP; điện thoại đã nối AP ESP, lỗi xuất hiện sau khi gửi thông tin cấu hình.

## Da lam

- Đọc trạng thái ESP qua GET `/nabi/status`: contract 4, protocol 3, `setup_state=failed`, `error_code=wifi_connect_timeout`.
- Thêm một retry AP+STA có độ trễ 3 giây sau lần retry tức thời của driver; sau đó dùng scan/backoff sẵn có.
- Hủy/reset retry timer khi nhận IP, dừng station hoặc bắt đầu kết nối AP khác.
- Thêm ba regression tests source-level cho hành vi retry và cleanup.
- Build thành công profile OSTB Nabi 3ST cloud AI, locale vi-VN; binary 2,795,376 byte, nhỏ hơn app partition `0x460000` (4,587,520 byte).
- Đọc live partition table và OTA metadata: `ota_0` tại `0x20000`, OTA sequence hợp lệ chọn OTA0. Ghi riêng app image vào OTA0; esptool xác minh hash, không ghi NVS, partition table, OTA metadata hoặc assets.
- Log boot sau flash xác nhận ESP kết nối Wi-Fi nhà và nhận IP. Đây là lần khởi động station từ thông tin đã lưu; nhánh AP+STA khi gửi cấu hình mới vẫn cần kiểm tra.
- Điện thoại rời AP setup sau khi ESP vào Wi-Fi nhà; API status không truy cập được qua địa chỉ LAN. Chưa xác nhận `setup_state=ready` sau khi gửi cấu hình mới.
- Cập nhật connected-device snapshot và FILE_INDEX theo bằng chứng mới; ghi nhận fixbug/worklog này.

## File code/docs da sua

- `iot/nabi-esp32/third_party/esp-wifi-connect/include/wifi_station.h` - thêm state/timer cho retry AP+STA.
- `iot/nabi-esp32/third_party/esp-wifi-connect/wifi_station.cc` - thêm retry có giới hạn và cleanup.
- `iot/nabi-esp32/scripts/tests/test_wifi_station_apsta_retry.py` - tạo regression tests.
- `iot/nabi-esp32/docs/agent-context/FILE_INDEX.md` - đồng bộ inventory với Git hiện tại.
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md` - cập nhật bằng chứng OTA0, hash và boot log.
- `docs/fixbug/nabi-esp-apsta-retry/001-fixbug-nabi-esp-apsta-retry.md` - tạo tài liệu nguyên nhân, thay đổi và giới hạn.
- `docs/worklog/2026-11-28/002-worklog-nabi-esp-apsta-retry.md` - tạo worklog.

## Tai lieu lien quan

- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md`
- `iot/nabi-esp32/docs/agent-context/ARCHITECTURE.md`
- `iot/nabi-esp32/docs/agent-context/TASK_ROUTING.md`
- `.codex/workflows/bugfix.md`
- `.codex/task-skills/bugfix.md`
- `docs/fixbug/nabi-esp-apsta-deadlock/001-fixbug-nabi-esp-apsta-deadlock.md`
- `docs/fixbug/nabi-esp-provision-reset/001-fixbug-nabi-esp-provision-reset.md`

## Commands

- `python3 -m unittest scripts.tests.test_wifi_station_apsta_retry scripts.tests.test_wifi_manager_apsta_locking -v` (tại `iot/nabi-esp32`): PASS - 6 test.
- Host unittest suite của `iot/nabi-esp32/scripts/tests`: PASS - 143 test, 1 skip do thiếu dependency C++23/mbedTLS/cJSON.
- `source /home/daovh/.espressif/v6.1/esp-idf/export.sh && idf.py --version && python3 scripts/build.py ostb/ostb-nabi-3st --config config.cloud-ai.json --language vi-VN`: PASS - ESP-IDF 6.1, ESP32-S3; app còn 39% dung lượng partition nhỏ nhất.
- GET `/nabi/status` qua ADB và Wi-Fi Nabi: PASS - trả `wifi_connect_timeout`.
- `esptool read-flash 0x8000 0x1000 /tmp/ostb-partitions.bin`: PASS - bảng live khớp profile; OTA0/OTA1 đều `0x460000`.
- `otatool.py --partition-table-file /tmp/ostb-partitions.bin --port /dev/ttyACM0 --baud 460800 read_otadata`: PASS - sequence 1 có CRC hợp lệ, chọn OTA0; bản sao còn lại erased.
- `esptool write-flash ... 0x20000 build/nabi.bin`: PASS - chỉ ghi OTA0 app; hash ghi được xác minh.
- `idf.py monitor --port /dev/ttyACM0 --print-filter "WifiStation:I WifiManager:I WifiBoard:I *:E"`: PASS - ESP boot và kết nối Wi-Fi; log cũng báo model partition không tồn tại, chưa điều tra.
- GET `/nabi/status` tới địa chỉ LAN sau boot: BLOCKED - connection refused; setup AP đã không còn hoạt động trên điện thoại.
- `git diff --check`: PASS.
- `python3 .codex/tools/update_worklog_learning.py --check`: PASS - 19 history/task-skill files khớp nguồn worklog.
- `.codex/tools/validate_codex_integrity.ps1`: SKIPPED - môi trường không có `pwsh` hoặc `powershell`; inventory Git và whitespace của file mới đã được kiểm tra riêng.

## Loi/Rui ro

- Da fix: AP+STA có retry trễ hữu hạn để xử lý lần liên kết có thể bị ảnh hưởng khi radio đổi kênh.
- Chua fix: Chưa kiểm tra lại nhánh AP+STA bằng lần gửi cấu hình mới; chưa xác nhận status `ready` qua app.
- Can kiem tra tiep: Giữ nút BOOT để mở AP cấu hình, dùng điện thoại kết nối AP và gửi lại cấu hình qua ứng dụng; xác nhận `setup_state=ready`.
- Ảnh LCD ESP chưa có trong phiên; thiết bị được nhận diện qua API trạng thái `/nabi/status`.

## Ty le hoan thanh

- Hoan thanh: Code, host tests, build, đọc live partition/OTA state và flash OTA0.
- Dang do: Nghiệm thu AP+STA cần gửi lại cấu hình sau khi mở AP setup; status `ready` chưa được đọc.

## Tu danh gia va toi uu phien sau

- Chat luong dau ra: tot - lỗi được khoanh vùng ở pha STA join sau khi POST cấu hình được nhận; thêm retry hữu hạn và kiểm chứng build/host.
- Muc do hoan thanh task: implementation đã nạp; nghiệm thu gửi lại cấu hình còn thiếu.
- Bang chung kiem chung: status API trước flash `wifi_connect_timeout`, 6 test tập trung, 143 test suite (1 skip), build ESP32-S3, live OTA metadata chọn OTA0, esptool verify và log boot Wi-Fi connected.
- Diem ton token/chua toi uu: một lần gọi focused test từ repo root dùng sai module path; chạy lại từ thư mục firmware và đạt.
- Cach toi uu cho phien sau: sau khi flash, xác nhận riêng boot STA từ NVS và lần provision AP+STA; không dùng một kết quả thay cho kết quả còn lại.
- Task-skill can doc lan sau: `.codex/task-skills/bugfix.md`
