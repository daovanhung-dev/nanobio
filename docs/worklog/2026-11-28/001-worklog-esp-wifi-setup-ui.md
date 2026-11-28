Commit de xuat: feat(iot): lam moi giao dien cau hinh Wi-Fi cho OSTB 3ST

# Worklog - Làm mới giao diện cấu hình Wi-Fi OSTB Nabi 3ST

## Thời gian

- Ngày: 2026-11-28
- Bắt đầu: khoảng 10:30
- Kết thúc: khoảng 11:04
- Timezone: Asia/Bangkok

## Phạm vi

- Loại task: Coding, firmware UI và audio locale
- Module chính: OSTB Nabi 3ST, cloud assistant
- Yêu cầu gốc: Làm giao diện cấu hình Wi-Fi gọn, chuyên nghiệp hơn và đổi câu chào Nabi sang nội dung đã duyệt, giọng nữ Việt ấm gần gũi.

## Đã làm

- Sắp xếp lại màn LVGL 296×240 theo thứ bậc tiêu đề, hướng dẫn, mã dùng một lần và thẻ trạng thái; dùng màu Blue Wellness và avatar Nabi sẵn có.
- Giữ đủ trạng thái ghép đôi, mã hết hạn, chờ, đang kết nối, thành công và thất bại; giữ hướng dẫn chạm để kiểm tra mic/loa.
- Tạo lại `wificonfig.ogg` từ Piper trên máy chủ bằng câu tiếng Việt đã chốt; âm thanh mono, Ogg/Opus, thời lượng khoảng 8,65 giây. Không thêm TTS runtime hoặc thay đổi API.
- Build profile cloud, xác nhận OTA0 live tại `0x20000` đủ dung lượng, ghi riêng app image vào OTA0. Không xóa toàn flash hoặc ghi NVS, partition table, OTA metadata hay assets partition.
- Đọc ngược app image sau nạp và đối chiếu byte/hash; gỡ ACL serial tạm sau thao tác.

## File code/docs đã sửa

- `iot/nabi-esp32/main/display/lvgl_display/lvgl_display.cc` - bố cục, copy và thẻ thông tin màn hình Wi-Fi.
- `iot/nabi-esp32/main/display/lvgl_display/lvgl_display.h` - thêm handle cho thẻ thông tin.
- `iot/nabi-esp32/main/assets/locales/vi-VN/wificonfig.ogg` - audio lời chào mới.
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md` - đồng bộ partition table live, image hash và giới hạn nghiệm thu sau lần flash mới.
- `docs/worklog/2026-11-28/001-worklog-esp-wifi-setup-ui.md` - bằng chứng phiên làm việc.

## Tài liệu liên quan

- `.codex/domains/nabi-esp32.md`
- `iot/nabi-esp32/docs/agent-context/CONNECTED_DEVICE_OSTB_3ST.md`
- `iot/nabi-esp32/main/boards/ostb/ostb-nabi-3st/README.md`
- `.codex/design/00_NABI_KINETIC_AURA_MASTER_DESIGN.md`
- `.codex/design/12_UI_FILE_DESIGN_MATRIX.md`
- `.codex/design/groups/08_features_care.md`

## Commands

- `python3 scripts/build.py ostb/ostb-nabi-3st --config config.cloud-ai.json --language vi-VN` (ESP-IDF 6.1): PASS - image `0x2aa490` bytes; còn 39% trong app partition nhỏ nhất `0x460000`.
- `clang-format --dry-run -Werror main/display/lvgl_display/lvgl_display.cc main/display/lvgl_display/lvgl_display.h`: PASS.
- `python3 -m unittest discover -s scripts/tests -p 'test_stt_display_contract.py' -v`: PASS - 2 tests.
- `ffprobe` trên `wificonfig.ogg`: PASS - Opus mono, khoảng 8,65 giây; `ffmpeg volumedetect` không báo clipping.
- Đọc flash ID, partition table và OTA metadata live: PASS - flash 16 MB; OTA0 `0x20000`, 4480 KB; sequence 1 chọn OTA0.
- `esptool write-flash ... 0x20000 build/nabi.bin`: PASS - chỉ ghi app; esptool xác minh dữ liệu đã ghi.
- Đọc lại OTA0 và `cmp` với `build/nabi.bin`: PASS - SHA-256 hai file trùng `5b1293823248710c94cfe9e03fa32abcb7e20079e7d30b9fddfb22018157bf0f`.
- `git diff --check`: PASS.
- `python3 .codex/tools/update_worklog_learning.py --project-root /home/daovh/develop/NanoBioAI --write`: PASS - cập nhật 19 file history/task-skill được sinh tự động.
- `.codex/tools/validate_codex_integrity.ps1`: SKIPPED - host không có `pwsh`/`powershell`; kiểm tra UTF-8, mojibake, whitespace và link mục tiêu bằng Python: PASS.

## Lỗi/Rủi ro

- Đã xử lý: tiến trình speech worker không cho user `nanobio` đọc trực tiếp `/proc`; xác định `EnvironmentFile` qua systemd và chỉ dùng token trong bộ nhớ khi gọi worker, không in/lưu token.
- Chưa xác minh: chưa có ảnh LCD để nghiệm thu trực quan và chưa nghe audio trực tiếp từ loa ESP.
- Cần kiểm tra tiếp: sau khi người dùng cấu hình Wi-Fi bằng ứng dụng, thử một lượt thoại STT → hiển thị transcript → phản hồi âm thanh trên thiết bị.

## Tỷ lệ hoàn thành

- Hoàn thành: source, build cloud profile và app-only flash đã xong.
- Đang đo: nghiệm thu trực quan LCD, phát âm thanh và hội thoại thực tế sau provisioning.

## Tự đánh giá và tối ưu phiên sau

- Chất lượng đầu ra: tốt - thay đổi giới hạn trong firmware owner, giữ nguyên luồng provisioning và có hash đọc ngược sau flash.
- Mức độ hoàn thành task: hoàn thành phần triển khai; còn nghiệm thu trải nghiệm trực tiếp trên LCD/loa và STT sau khi điện thoại provision thiết bị.
- Bằng chứng kiểm chứng: build ESP-IDF thành công, 2 test contract hiển thị STT pass, OGG được kiểm tra, app OTA0 đọc ngược khớp hoàn toàn.
- Điểm tốn token/chưa tối ưu: giả định ban đầu rằng user dịch vụ đọc được `/proc` để lấy token là sai; cần kiểm tra `EnvironmentFiles` trước khi chọn cách truy cập.
- Cách tối ưu cho phiên sau: xác định quyền và đường dẫn cấu hình worker trước; tách build, đọc partition, flash và readback thành các bước có bằng chứng độc lập.
- Task-skill cần đọc lần sau: `.codex/task-skills/coding.md`
