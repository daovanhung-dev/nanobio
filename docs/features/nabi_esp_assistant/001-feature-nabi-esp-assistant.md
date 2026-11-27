Commit de xuat: feat(nabi-esp): provision ESP OSTB qua server NanoBio

# Nabi - Siêu trợ lý AI kết nối ESP OSTB 3ST

## Trạng thái

PO intent đã được duyệt theo kế hoạch người dùng ngày 2026-11-17. App đăng nhập online trước khi cấu hình, lưu credential mã hóa tới khi logout; sau đó người dùng nối AP WPA2 của ESP và gửi Wi‑Fi cùng account credential qua API local. Không cần dữ liệu di động trong bước AP. ESP lưu account credential trong NVS, tự vào Wi‑Fi và xác thực qua HTTPS device-login trước khi dùng voice trực tiếp với NanoBio server. Tính năng vẫn Draft và release-gated; Tech, QA, Privacy chưa sign-off.

## Trải nghiệm

Người dùng đăng nhập Nabi thành công khi điện thoại có Internet. Khi nối vào AP WPA2 `Nabi-xxxx`, người dùng nhập SSID/password Wi‑Fi 2.4 GHz; app gửi Wi‑Fi cùng account credential qua `http://192.168.4.1/nabi/provision` mà không cần mobile data. ESP kiểm tra việc lưu Wi‑Fi vào NVS bằng cách đọc lại, giữ AP hoạt động khi STA kết nối và xác thực qua `/api/v1/iot/devices/credentials/login`. App đọc `/nabi/status` mỗi giây để hiển thị tiến trình; chỉ báo kết nối hoàn tất ở trạng thái `voice_ready`, khi WSS voice v3 mở. ESP đóng AP sau 15 giây ở trạng thái sẵn sàng. Backend PostgreSQL chỉ lưu Argon2 password hash; device token lưu hash.

Nếu Wi‑Fi không kết nối được hoặc xác thực/kênh thoại lỗi, ESP giữ AP để người dùng có thể xem lỗi/thử lại. Do AP+STA có thể làm điện thoại tạm rời AP khi đổi kênh, app retry các lỗi mạng cục bộ trong tối đa 4 phút.

Sau khi ghép, app hiển thị thiết bị thuộc tài khoản, cho đổi tên, bật/tắt consent, xác nhận mở dữ liệu nhạy cảm trong 5 phút hoặc thu hồi. Consent identity, profile_goals, sensitive_health và recent_tracking mặc định tắt. Thiết lập AP chỉ cho thao tác trong Android debug; release vẫn khóa.

## Kiến trúc

- App Nabi lưu account credential đã mã hóa trong SQLite bằng Android Keystore và quản lý thiết bị qua API đăng nhập.
- ESP lấy access/refresh token từ server; access token chỉ giữ RAM, refresh token xoay vòng và lưu trong NVS.
- ESP gửi voice tới NanoBio server qua WSS; STT, AI và TTS ở server; app không relay audio.
- ESP báo trạng thái local (`saving`, `connecting_wifi`, `authenticating_server`, `voice_ready`, `failed`) qua `/nabi/status`; lỗi provisioning được trả bằng mã lỗi không chứa thông tin đăng nhập.
- Speech worker chạy nội bộ trên loopback. Audio/transcript không được ghi vào log hoặc file.
- Cloud contract/profile tách biệt với local phone-AI contract và config.local-ai.json.

## Trạng thái source và acceptance

- Flutter page/runtime, Android local/crypto bridge, backend device-login source/test và OSTB cloud firmware profile có source.
- Flutter analyze, backend focused tests/Ruff/mypy, Android debug build và ESP-IDF build pass. Device-login endpoint đã deploy trong release riêng; service active, health/OpenAPI pass.
- Firmware cloud v4 với sửa khóa NVS đã được ghi app-only vào OTA0; esptool xác minh hash, OTA metadata giữ nguyên và monitor xác nhận AP khởi động. App 2.0.0 trước đó báo lỗi lưu; host hiện không kết nối ADB với điện thoại sau khi board được cắm USB.
- Image hiện trên board: `iot/nabi-esp32/build/nabi.bin`, 2.762.128 byte, SHA-256 `ea4e64fdb7269e43d8c9dff1bf907026aa082077f625e089cdf9226ed226efa8`. Khóa NVS mới có compile-time checks; app JSON contract không đổi.
- Chưa thử lại sau lần nạp: lưu Wi‑Fi, device-login/refresh/revocation, WSS voice round trip, consent, reconnect, mất Internet và TTS ra loa ESP.
- Release gate chỉ mở sau Tech, QA, Privacy sign-off và acceptance trên OSTB 3ST thật.

## Tài liệu

- [DD Overall](../../DD/nabi_esp_assistant/Overall.md)
- [DD Features](../../DD/nabi_esp_assistant/List_Features.md)
- [Worklog triển khai credential](../../worklog/2026-11-17/003-worklog-nabi-account-credential-setup.md)
- [Worklog build và nạp cloud v4](../../worklog/2026-11-18/001-worklog-nabi-esp-cloud-v4-flash.md)
- [Worklog sửa lỗi provisioning Wi-Fi](../../worklog/2026-11-18/002-worklog-nabi-esp-provision-reset.md)
- [Worklog sửa giới hạn tên khóa NVS](../../worklog/2026-11-18/003-worklog-nabi-esp-nvs-key-limit.md)
