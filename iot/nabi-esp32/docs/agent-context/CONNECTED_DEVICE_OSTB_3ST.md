# Hồ sơ thiết bị ESP: OSTB 3ST

## Mục đích và phạm vi

Lần kiểm tra trực tiếp gần nhất ngày **2026-11-28**: live flash/partition table được đọc lại trước khi nạp image cloud mới; OTA0 được chọn, image app-only đã ghi và đọc ngược khớp SHA-256. Image có giao diện Wi‑Fi cấu hình mới và lời chào OGG mới. Chưa có log boot sau lần ghi, ảnh LCD hoặc nghe thử loa; hội thoại STT → AI → TTS vẫn chưa được nghiệm thu trực tiếp. Bằng chứng kết nối Wi‑Fi/server/WSS gần nhất vẫn là log ngày 2026-11-18. Mọi task IoT/ESP32 phải đọc hồ sơ này trước khi chọn source hoặc chạy lệnh trên thiết bị. Chỉ áp dụng chân và giới hạn board khi target là OSTB 3ST; board khác phải dùng cấu hình riêng.

Hồ sơ tách dữ liệu thành ba mức bằng chứng:

- **Đọc từ thiết bị:** lấy bằng esptool qua USB Serial/JTAG hoặc log boot; mô tả trạng thái tại thời điểm kiểm tra.
- **Theo source/build:** lấy từ cấu hình board, hợp đồng dùng chung và artifact vừa build; không tự chứng minh hành vi kết nối với điện thoại.
- **Chưa xác minh:** cần thử nghiệm hoặc bằng chứng vật lý chưa có.

Trong các lượt thao tác ngày 2026-11-18 và 2026-11-28, không backup hoặc dump NVS, Wi-Fi credentials, token, khóa ghép đôi hay dữ liệu người dùng. Các lần ghi firmware chỉ nhắm app OTA0 tại `0x20000`; không ghi bootloader, partition table, OTA metadata, NVS, assets hay `nvs_user`. ACL serial tạm được gỡ sau mỗi lượt thao tác.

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
| App image gần nhất được ghi | 2.794.640 byte (`0x2aa490`), SHA-256 `5b1293823248710c94cfe9e03fa32abcb7e20079e7d30b9fddfb22018157bf0f` | ESP-IDF 6.1 build ngày 2026-11-28; esptool ghi OTA0 và đọc ngược byte/hash khớp |
| App slot được chọn khi nạp | `ota_0`, offset `0x20000` | `otatool read_otadata` ngay trước lần ghi cuối: sequence `1`, CRC hợp lệ; image chỉ ghi vào vùng app OTA0. |
| NVS | Không dump hoặc ghi trực tiếp qua flash trong các lượt cập nhật này | Lệnh ghi chỉ nhắm app OTA0; không có lệnh ghi/erase NVS |

### Partition table đang nạp

Đã đọc trực tiếp 4 KB tại `0x8000` ngày 2026-11-28 trước khi ghi firmware. Bảng live hiện khớp partition CSV trong source/build. Cloud app Nabi được ghi riêng vào OTA0 live; firmware tìm assets theo label. Không ghi partition table.

| Tên | Loại/subtype | Offset | Kích thước |
| --- | --- | ---: | ---: |
| `nvs` | data / nvs | `0x9000` | `0x4000` (16 KB) |
| `otadata` | data / ota | `0xD000` | `0x2000` (8 KB) |
| `phy_init` | data / phy | `0xF000` | `0x1000` (4 KB) |
| `ota_0` | app / ota_0 | `0x20000` | `0x460000` (4,480 KB) |
| `ota_1` | app / ota_1 | `0x480000` | `0x460000` (4,480 KB) |
| `assets` | data / spiffs | `0x8E0000` | `0x5A0000` (5,760 KB) |
| `data` | data / littlefs | `0xE80000` | `0x178000` (1,504 KB) |
| `nvs_user` | data / nvs | `0xFF8000` | `0x8000` (32 KB) |

### Boot và kết nối đã kiểm tra

- Trước khi sửa, phone đang ở subnet AP ESP; GET `/nabi/status` trả `connecting_wifi` lặp lại trong khi app báo timeout.
- Regression test xác nhận nhánh scan AP+STA dispatch sự kiện sau khi `WifiManager` nhả mutex; firmware build thành công với ESP-IDF 6.1.
- Ngày 2026-11-18: firmware sửa AP+STA được ghi vào OTA0; log nối tiếp xác nhận Wi‑Fi, server login và WSS sau reboot.
- Trước lượt APSTA delayed-retry ngày 2026-11-28: image cloud/UI build trước đó được ghi riêng vào OTA0 `0x20000`; esptool xác minh và đọc ngược image khớp SHA-256. NVS, OTA metadata, partition table và assets không bị ghi.
- Với image build trước 2.794.640 byte, log nối tiếp xác nhận ESP kết nối Wi‑Fi và server chấp nhận device credentials. Lần mở WebSocket đầu tiên thất bại; sau reboot kiểm tra, log xác nhận kênh Nabi cloud WebSocket đã sẵn sàng.
- Ngày 2026-11-28: đọc lại live OTA metadata; sequence 1 có CRC hợp lệ và chọn `ota_0`. Ghi app-only image mới 2,795,376 byte, SHA-256 `69fe0b7e2c97eebd3b529646b1a36b67885688bb2c92bda9fb2bea60e0d5cf78` vào `ota_0` tại `0x20000`; esptool xác minh dữ liệu. Không ghi NVS, OTA metadata, partition table hoặc assets.
- Log boot của image mới xác nhận station kết nối Wi‑Fi nhà và nhận IP. Đây là khởi động station từ cấu hình đã lưu, chưa phải lượt provision AP+STA. Điện thoại rời AP setup; `/nabi/status` qua địa chỉ LAN từ chối kết nối nên chưa xác nhận trạng thái `ready` sau khi gửi cấu hình.
- Boot log image mới có `MODEL_LOADER: Can not find model in partition table`; chưa điều tra, tách khỏi kiểm tra Wi‑Fi.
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
| Partition source profile | CSV source và bảng live đọc ngày 2026-11-28 khớp: OTA app `ota_0` tại `0x20000`, `ota_1` tại `0x480000`; `assets` tại `0x8E0000`; `data` tại `0xE80000`; `nvs_user` tại `0xFF8000`. |
| LCD | NV3023, panel 240×296; giao diện landscape 296×240; SPI CLK/MOSI GPIO 9/10, CS/DC/reset GPIO 14/8/18, backlight GPIO 13; SPI 10 MHz; offset X/Y 24/0, swap XY và mirror X/Y bật; BGR |
| Touch | CST816-series, I2C address `0x15`; I2C port 1, SDA/SCL GPIO 12/11 |
| Audio | ES7210 microphone ADC và ES8311 speaker codec; 24 kHz input/output; I2S MCLK/BCLK/WS GPIO 5/15/16, mic DIN GPIO 7, speaker DOUT GPIO 6, amplifier enable GPIO 4 active-high |
| Nút | Boot GPIO 0; volume down/up GPIO 39/40 |
| Cloud assistant transport | Cloud contract v4; voice protocol v3; device-login qua `https://nanobio.s2w.click/api/v1/iot/devices/credentials/login`; WSS `/api/v1/iot/ws`; cấu hình tại WPA2 AP `192.168.4.1`, không cần mobile data |
| Cloud AP protection | AP WPA2 `Nabi-xxxx`; mật khẩu tạm 8 chữ số trên màn hình; mỗi phiên nhận một lần provision rồi chuyển sang station |
| Image AP-status trước sửa giới hạn khóa NVS | 2.762.128 byte, SHA-256 `e2436a7e42b4efb021755661d07bf88aa9cc9e81055adff7ab4e0d6847259eaf` | Image trước đó; được thay bằng bản sửa ngày 2026-11-18 |
| Cloud v4 + NVS-key + APSTA fix + Wi‑Fi setup UI/voice prompt image trước bản delayed-retry | `iot/nabi-esp32/build/nabi.bin`, 2.794.640 byte, SHA-256 `5b1293823248710c94cfe9e03fa32abcb7e20079e7d30b9fddfb22018157bf0f` | ESP-IDF 6.1 build; app-only OTA0 write/readback ngày 2026-11-28. |
| Cloud v4 + APSTA delayed-retry image mới nhất đã ghi | `iot/nabi-esp32/build/nabi.bin`, 2.795.376 byte, SHA-256 `69fe0b7e2c97eebd3b529646b1a36b67885688bb2c92bda9fb2bea60e0d5cf78` | ESP-IDF 6.1 build; app-only OTA0 write và hash verify ngày 2026-11-28. Log boot xác nhận Wi‑Fi; chưa re-provision AP+STA hoặc xác nhận LCD. |
| Local phone-AI profile | Contract v3; TCP port `8386`; OTA `/nabi/ota/`; WebSocket `/nabi/v1/`; provisioning BLE Security 2 |
| Phone-local hotspot | Android LocalOnlyHotspot cấp SSID/mật khẩu theo phiên; không cố định `NabiAI`/`12345678` |
| OTA source fallback | `CONFIG_OTA_URL=http://0.0.0.0:8386/nabi/ota/`, `CONFIG_OTA_URL_IGNORE_NVS=y`; lúc đã có gateway DHCP, firmware tạo URL `http://<gateway>:8386/nabi/ota/` |

## Giới hạn kết luận và việc còn lại

- Firmware cloud contract v4, sửa provisioning/NVS, deadlock AP+STA, UI setup và delayed retry đã được build và ghi riêng vào OTA0 live. ESP kết nối Wi‑Fi sau reboot; device login/WSS của image mới chưa được xác minh lại.
- Để kiểm tra trực tiếp nhánh AP+STA mới: giữ nút BOOT trên OSTB 3ST để gọi `EnterWifiConfigMode`, kết nối điện thoại vào setup AP, gửi cấu hình từ ứng dụng và xác nhận status `ready`.
- Chưa kiểm tra lại màn hình app hoặc trạng thái poller bằng điện thoại sau lần nạp mới. Unit test poller pass; lần provisioning hiện tại đã lưu cấu hình trước khi deadlock được sửa.
- Chưa nghiệm thu lượt trả lời thoại STT → AI → TTS, hồi phục sau nhiều chu kỳ tắt/bật hoặc hành vi khi app ở nền. Lần mở WSS đầu sau nạp bị từ chối; lần reboot kế tiếp mở thành công, nên cần theo dõi khi test giọng nói.
- Hiệu năng local AI trên điện thoại thử trước đây chưa đạt phản hồi trong thời gian quan sát.
- Feature Hub vẫn giữ cổng Tech/QA/Privacy trước phát hành. Chưa có ảnh/video LCD. Không suy ra hình LCD từ log khởi tạo.
- Cloud contract v4, Wi‑Fi, server device login và WSS voice đã được thấy trên board qua log ngày 2026-11-18 và image build trước 2.794.640 byte. Với image APSTA delayed-retry mới, boot log xác nhận Wi‑Fi; device login/WSS, provisioning AP+STA, nội dung LCD, phát âm thanh và hội thoại đầu-cuối chưa được xác minh lại. Consent/revoke và app UI cũng chưa được nghiệm thu. Nếu board/firmware/partition hoặc host thay đổi, đọc lại thiết bị trước thao tác; giữ ranh giới giữa dữ liệu đo trực tiếp, source/build và chưa xác minh. Không ghi mật khẩu, token, khóa ghép đôi, transcript, audio, MAC đầy đủ hoặc serial vào agent context.
