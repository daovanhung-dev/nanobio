# Hồ sơ thiết bị ESP: OSTB 3ST

## Mục đích và phạm vi

Lần kiểm tra trực tiếp gần nhất ngày **2026-11-18**: app từng timeout trong lúc ESP giữ trạng thái `connecting_wifi`. Nguyên nhân là callback scan AP+STA gọi lại `WifiManager` khi mutex còn khóa. Firmware sửa đã được ghi riêng vào OTA0; sau reboot ESP kết nối Wi‑Fi, đăng nhập server và mở được WebSocket voice. Chưa thử một lượt hội thoại qua mic/loa; app UI chưa được kiểm tra lại sau khi ADB điện thoại rời kết nối. Mọi task IoT/ESP32 phải đọc hồ sơ này trước khi chọn source hoặc chạy lệnh trên thiết bị. Chỉ áp dụng chân và giới hạn board khi target là OSTB 3ST; board khác phải dùng cấu hình riêng.

Hồ sơ tách dữ liệu thành ba mức bằng chứng:

- **Đọc từ thiết bị:** lấy bằng esptool qua USB Serial/JTAG hoặc log boot; mô tả trạng thái tại thời điểm kiểm tra.
- **Theo source/build:** lấy từ cấu hình board, hợp đồng dùng chung và artifact vừa build; không tự chứng minh hành vi kết nối với điện thoại.
- **Chưa xác minh:** cần thử nghiệm hoặc bằng chứng vật lý chưa có.

Trong các lần thao tác ngày 2026-11-18, không backup hoặc dump NVS, Wi-Fi credentials, token, khóa ghép đôi hay dữ liệu người dùng. Hai lần ghi firmware chỉ nhắm app OTA0 tại `0x20000`; không ghi bootloader, partition table, OTA metadata, NVS, assets hay `nvs_user`. ACL serial tạm đã được gỡ sau khi hoàn tất thao tác thiết bị.

## Đọc trực tiếp từ thiết bị

| Thuộc tính | Giá trị | Bằng chứng |
| --- | --- | --- |
| Chip | ESP32-S3, package QFN56, revision 0.2 | `esptool chip-id`, trước và sau ghi |
| CPU/tính năng | Dual Core + LP Core, tối đa 240 MHz; Wi-Fi và Bluetooth LE | `esptool chip-id` |
| Tinh thể | 40 MHz | `esptool chip-id` |
| PSRAM | 8 MB embedded PSRAM, cấu hình AP_3v3 | `esptool chip-id` và boot log |
| Giao tiếp USB | USB-Serial/JTAG | esptool và USB descriptor; cổng có thể đổi |
| Cổng tại lần kiểm tra | `/dev/ttyACM0`; ACL tạm đã gỡ sau khi nạp | Host ngày 2026-11-18 |
| Flash | 16 MB; manufacturer ID `0x68`, device ID `0x4018`; quad/4 data lines; 3.3 V | `esptool flash-id` |
| Secure Boot | Tắt | `esptool get-security-info`, đọc trước khi ghi ngày 2026-10-23; không thay đổi eFuse trong task này |
| Flash Encryption | Tắt; `SPI_BOOT_CRYPT_CNT=0` | `esptool get-security-info`, đọc trước khi ghi ngày 2026-10-23 |
| Firmware project | Nabi; preserved OTA compatibility SKU `ostb-xiaozhi-3st` | Serial boot sau khi ghi app |
| Firmware version/build cuối đọc từ board | Nabi `2.5.3`, ESP-IDF `v6.1`, locale `vi-VN`, cloud contract v4 | Boot log ngày 2026-11-18 |
| App image hiện đã nạp | 2.762.400 byte (`0x2a26a0`), SHA-256 `91e8770458488c2177a28c2d694c9be8f0b2f56b8baafb64ab56775b8f77539d` | ESP-IDF `app-flash` ghi OTA0 và xác minh hash ngày 2026-11-18 |
| App slot được chọn khi nạp | `ota_0`, offset `0x20000` | OTA metadata trước và sau khi ghi: sequence `1`, CRC hợp lệ; metadata được giữ nguyên. Chỉ app image được ghi. |
| NVS | Không dump hoặc ghi trực tiếp qua flash trong lượt này | Lệnh ghi chỉ nhắm app OTA0; không có lệnh ghi/erase NVS |

### Partition table đang nạp

Đã đọc trực tiếp 4 KB tại `0x8000` ngày 2026-11-18 trước khi ghi firmware. Bảng live khác partition CSV trong source/build. Cloud app Nabi được ghi riêng vào OTA0 live; firmware tìm assets theo label. Không ghi partition table để làm chúng khớp nhau.

| Tên | Loại/subtype | Offset | Kích thước |
| --- | --- | ---: | ---: |
| `nvs` | data / nvs | `0x9000` | `0x4000` (16 KB) |
| `otadata` | data / ota | `0xD000` | `0x2000` (8 KB) |
| `phy_init` | data / phy | `0xF000` | `0x1000` (4 KB) |
| `ota_0` | app / ota_0 | `0x20000` | `0x3F0000` (4,032 KB) |
| `ota_1` | app / ota_1 | `0x410000` | `0x3F0000` (4,032 KB) |
| `assets` | data / spiffs | `0x800000` | `0x800000` (8,192 KB) |

### Boot và kết nối đã kiểm tra

- Trước khi sửa, phone đang ở subnet AP ESP; GET `/nabi/status` trả `connecting_wifi` lặp lại trong khi app báo timeout.
- Regression test xác nhận nhánh scan AP+STA dispatch sự kiện sau khi `WifiManager` nhả mutex; firmware build thành công với ESP-IDF 6.1.
- App image mới được ghi ở OTA0 `0x20000`; esptool xác minh hash. NVS, OTA metadata, partition table và assets được giữ nguyên.
- Sau khi ghi, log nối tiếp xác nhận ESP kết nối Wi‑Fi và server chấp nhận device credentials. Lần mở WebSocket đầu tiên thất bại; sau reboot kiểm tra, log xác nhận kênh Nabi cloud WebSocket đã sẵn sàng.
- Server `/health/ready` trả HTTP 200; `nanobio-backend`, `nanobio-iot-speech-worker` và `ollama` đều active.
- Điện thoại rời ADB sau khi nạp nên chưa kiểm tra lại UI/poller trên thiết bị. Kiểm thử poller Flutter hiện có vẫn pass.
- Chưa phát câu nói qua mic/loa để xác nhận STT → AI → TTS end-to-end. Không ghi token, key, mã ghép đôi, SSID hoặc mật khẩu vào hồ sơ.
- Đã gỡ ACL serial tạm `u:daovh:rw` sau khi kiểm tra. Chưa có ảnh/video để xác nhận nội dung LCD; log khởi tạo không phải bằng chứng hiển thị vật lý.

## Cấu hình OSTB 3ST trong source/build

Nguồn: [`README.md`](../../main/boards/ostb/ostb-nabi-3st/README.md), [`config.h`](../../main/boards/ostb/ostb-nabi-3st/config.h), [`config.json`](../../main/boards/ostb/ostb-nabi-3st/config.json), [`config.local-ai.json`](../../main/boards/ostb/ostb-nabi-3st/config.local-ai.json), [`partition CSV`](../../partitions/ostb-nabi-3st-16m.csv), và [hợp đồng Nabi](../../../nabi_esp_contract.json).

Giá trị dưới đây mô tả source/build, không phải phép đọc từng chân hoặc ngoại vi trên bo mạch:

| Thành phần | Cấu hình source/build |
| --- | --- |
| Board/build identity | Display label `OSTB Nabi 3ST`; manufacturer `ostb`; preserved type/variant ID `ostb-xiaozhi-3st`; target `esp32s3` |
| Flash build options | 16 MB, DIO, 80 MHz |
| Partition source profile | CSV source: OTA app `ota_0` tại `0x20000`, `ota_1` tại `0x480000`; `assets` tại `0x8E0000`; `data` tại `0xE80000`; `nvs_user` tại `0xFF8000`. Bảng live hiện tại khác các offset/kích thước này. |
| LCD | NV3023, panel 240×296; giao diện landscape 296×240; SPI CLK/MOSI GPIO 9/10, CS/DC/reset GPIO 14/8/18, backlight GPIO 13; SPI 10 MHz; offset X/Y 24/0, swap XY và mirror X/Y bật; BGR |
| Touch | CST816-series, I2C address `0x15`; I2C port 1, SDA/SCL GPIO 12/11 |
| Audio | ES7210 microphone ADC và ES8311 speaker codec; 24 kHz input/output; I2S MCLK/BCLK/WS GPIO 5/15/16, mic DIN GPIO 7, speaker DOUT GPIO 6, amplifier enable GPIO 4 active-high |
| Nút | Boot GPIO 0; volume down/up GPIO 39/40 |
| Cloud assistant transport | Cloud contract v4; voice protocol v3; device-login qua `https://nanobio.s2w.click/api/v1/iot/devices/credentials/login`; WSS `/api/v1/iot/ws`; cấu hình tại WPA2 AP `192.168.4.1`, không cần mobile data |
| Cloud AP protection | AP WPA2 `Nabi-xxxx`; mật khẩu tạm 8 chữ số trên màn hình; mỗi phiên nhận một lần provision rồi chuyển sang station |
| Image AP-status trước sửa giới hạn khóa NVS | 2.762.128 byte, SHA-256 `e2436a7e42b4efb021755661d07bf88aa9cc9e81055adff7ab4e0d6847259eaf` | Image trước đó; được thay bằng bản sửa ngày 2026-11-18 |
| Cloud contract v4 + NVS-key + APSTA deadlock fix image hiện trên board | `iot/nabi-esp32/build/nabi.bin`, 2.762.400 byte, SHA-256 `91e8770458488c2177a28c2d694c9be8f0b2f56b8baafb64ab56775b8f77539d` | ESP-IDF 6.1 build; app-only OTA0 flash/hash verify, Wi‑Fi/server auth và WSS-ready log ngày 2026-11-18 |
| Local phone-AI profile | Contract v3; TCP port `8386`; OTA `/nabi/ota/`; WebSocket `/nabi/v1/`; provisioning BLE Security 2 |
| Phone-local hotspot | Android LocalOnlyHotspot cấp SSID/mật khẩu theo phiên; không cố định `NabiAI`/`12345678` |
| OTA source fallback | `CONFIG_OTA_URL=http://0.0.0.0:8386/nabi/ota/`, `CONFIG_OTA_URL_IGNORE_NVS=y`; lúc đã có gateway DHCP, firmware tạo URL `http://<gateway>:8386/nabi/ota/` |

## Giới hạn kết luận và việc còn lại

- Firmware cloud contract v4, sửa provisioning/NVS và deadlock AP+STA đã được build và ghi riêng vào OTA0 live; ESP kết nối Wi‑Fi, xác thực server, rồi mở WebSocket voice sau reboot.
- Chưa kiểm tra lại màn hình app hoặc trạng thái poller bằng điện thoại sau lần nạp mới. Unit test poller pass; lần provisioning hiện tại đã lưu cấu hình trước khi deadlock được sửa.
- Chưa nghiệm thu lượt trả lời thoại STT → AI → TTS, hồi phục sau nhiều chu kỳ tắt/bật hoặc hành vi khi app ở nền. Lần mở WSS đầu sau nạp bị từ chối; lần reboot kế tiếp mở thành công, nên cần theo dõi khi test giọng nói.
- Hiệu năng local AI trên điện thoại thử trước đây chưa đạt phản hồi trong thời gian quan sát.
- Feature Hub vẫn giữ cổng Tech/QA/Privacy trước phát hành. Chưa có ảnh/video LCD. Không suy ra hình LCD từ log khởi tạo.
- Cloud contract v4 app image đã được ghi và esptool xác minh byte/hash; Wi‑Fi, server device login và kết nối WSS voice đã được thấy trên board. Chưa nghiệm thu âm thanh đầu-cuối, consent, revoke hoặc app UI sau lần cập nhật. Nếu board/firmware/partition hoặc host thay đổi, đọc lại thiết bị trước thao tác; giữ ranh giới giữa dữ liệu đo trực tiếp, source/build và chưa xác minh. Không ghi mật khẩu, token, khóa ghép đôi, transcript, audio, MAC đầy đủ hoặc serial vào agent context.
