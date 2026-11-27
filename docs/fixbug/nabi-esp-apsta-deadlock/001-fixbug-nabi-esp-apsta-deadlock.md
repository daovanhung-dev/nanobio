Commit de xuat: fix(iot): ngăn deadlock AP+STA khi provision Nabi

# Fix bug ESP bị kẹt ở connecting_wifi

## Triệu chứng

Sau khi app gửi cấu hình, app tiếp tục chờ rồi timeout. Trong lúc đó GET `/nabi/status` trên AP của ESP vẫn trả `connecting_wifi`.

## Nguyên nhân

Nhánh provisioning giữ Wi‑Fi config AP trong khi khởi động station. `WifiManager::StartStation(true)` giữ mutex khi gọi `WifiStation::Start(true)`. Nhánh AP+STA khởi chạy scan rồi gọi callback scan đồng bộ; callback gọi `NotifyEvent()`, khóa lại cùng mutex và làm task setup đứng vô hạn.

## Sửa đổi

- Dời thông báo `Scanning` của nhánh AP+STA tới sau khi `StartStation` cập nhật trạng thái station và nhả mutex.
- Không gọi callback scan đồng bộ trong `WifiStation::Start`; bỏ scan/callback trùng nếu driver phát `STA_START` sau khi AP+STA đã tự bắt đầu scan.
- Giữ nguyên contract `/nabi/status` và payload provisioning.
- Thêm regression test cho thứ tự nhả mutex và dispatch callback.

## Kết quả xác minh

- Test hồi quy mới: 3 test pass; test poller Flutter hiện có: 3 test pass.
- Build OSTB Nabi 3ST thành công với ESP-IDF 6.1. Firmware app-only được ghi vào OTA0 tại `0x20000`; esptool xác minh hash. Không xóa NVS.
- Log ESP sau nạp xác nhận kết nối Wi‑Fi và đăng nhập server. Lần WSS đầu tiên bị từ chối; sau reboot kiểm tra, ESP mở được cloud WebSocket voice.
- Backend `/health/ready` trả 200; backend, speech worker và Ollama đều active.

## Còn cần kiểm tra

Điện thoại rời ADB sau khi nạp nên chưa xác nhận lại UI/poller trên app. Chưa thực hiện một lượt nói qua mic và nghe phản hồi TTS; WSS-ready chưa thay thế cho phép thử audio end-to-end. Lần WSS đầu sau nạp trả 403; lần reboot tiếp theo mở thành công và cần được theo dõi trong lượt thử giọng nói.
