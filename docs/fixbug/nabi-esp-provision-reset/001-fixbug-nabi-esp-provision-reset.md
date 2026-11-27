Commit de xuat: fix(nabi-esp): giu AP va xac nhan provisioning Wi-Fi

# Fixbug — ESP quay lại AP sau khi gửi Wi-Fi

## Hiện tượng

Điện thoại nối AP của ESP, gửi Wi-Fi nhà từ app nhưng thiết bị không duy trì
kết nối. Người dùng thấy ESP khởi động lại hoặc phát AP trở lại; credential
Wi-Fi dường như không được lưu.

Màn hình app hiện báo thiết lập thất bại và chưa có ESP liên kết. Đã xác định
nguyên nhân của lỗi lưu hiện tại trong firmware: ESP-IDF 6.1 giới hạn tên khóa
NVS tối đa 15 ký tự (16 byte gồm ký tự kết thúc). Firmware dùng `account_password`
(16 ký tự) và `provision_pending` (17 ký tự); NVS từ chối ghi/đọc các khóa này.
Provision handler gặp lỗi ở bước lưu account, trả `nvs_write_failed` trước khi
chạy bước lưu Wi-Fi. App hiển thị chung lỗi lưu cấu hình cho mã này và
`wifi_save_failed`.

Reset vật lý của lần báo lỗi trước chưa có boot log để xác định reset reason.
Bản sửa trước đã giữ AP trong lúc STA kết nối để lần thất bại sau không làm mất
kênh theo dõi cục bộ.

## Thay đổi

- Lưu cấu hình Wi-Fi bằng thao tác thay thế danh sách đã kiểm tra lỗi; đọc lại
  SSID/mật khẩu từ NVS để xác nhận dữ liệu đã lưu. Khi lỗi, giữ cấu hình trước
  và trả mã lỗi an toàn về app.
- Kiểm tra từng thao tác ghi/commit NVS cho account credential và token; tránh
  dùng `ESP_ERROR_CHECK` để biến lỗi ghi chuỗi thành panic/reboot.
- Đổi khóa lưu account thành tên ngắn hợp lệ (`account_pw`, `prov_pending`),
  cập nhật mọi đường đọc/ghi và thêm `static_assert` so với giới hạn ESP-IDF.
  Tên trường JSON app–ESP giữ nguyên; NVS không bị xóa.
- Giữ AP trong lúc STA thử nối mạng nhà. Wi-Fi timeout dừng STA, giữ AP và đưa
  trạng thái `failed` để người dùng có thể thử lại.
- Thêm `setup_state` vào `/nabi/status`. App poll trạng thái local, tự retry khi
  AP+STA làm mạng điện thoại gián đoạn ngắn, và chỉ báo hoàn tất khi server auth
  thành công cùng WebSocket voice mở. ESP đóng AP 15 giây sau trạng thái đó.
- Gỡ log SSID khỏi các đường provisioning/Wi-Fi được chỉnh trong bản sửa.

## Xác minh

| Hạng mục | Kết quả |
|---|---|
| ESP-IDF cloud build, OSTB 3ST, `vi-VN` | PASS |
| Kiểm tra giới hạn tên khóa NVS trong ESP-IDF 6.1 | PASS — giới hạn 15 ký tự; hai khóa cũ vượt giới hạn |
| Compile-time key-length assertions | PASS — được xác nhận trong build |
| Flutter analyze cho file/runtime liên quan | PASS |
| Test bridge và setup-status poller | PASS — 5 tests |
| Flutter Android debug APK build | PASS; APK chưa cài theo kế hoạch người dùng tự chạy |
| Flash firmware sửa khóa NVS | PASS — app image ghi riêng vào OTA0 tại `0x20000`; hash được esptool xác minh |
| Boot và AP sau flash | PASS — monitor xác nhận firmware setup và AP marker; OTA metadata trước/sau không đổi |
| Gửi Wi-Fi từ APK tới `voice_ready` | Chưa xác minh lại sau bản sửa khóa NVS; điện thoại không còn kết nối ADB trong lúc nạp |

Firmware artifact mới `iot/nabi-esp32/build/nabi.bin`: 2.762.128 byte, SHA-256
`ea4e64fdb7269e43d8c9dff1bf907026aa082077f625e089cdf9226ed226efa8`; image này
đã được nạp vào OTA0 và boot tới AP cấu hình.

## Giới hạn còn lại

NVS-key fix đã được cài; cần nối lại điện thoại với app và gửi cấu hình lần nữa.
Xác nhận POST được chấp nhận, ESP giữ AP trong lúc kết nối, và status chuyển tới
`voice_ready` nếu Wi-Fi/server hợp lệ. Không dump NVS hoặc ghi phân vùng khác.
