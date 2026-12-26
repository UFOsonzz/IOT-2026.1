# Dựng thiết bị thật

Làm xong bước 1 và 2 trong [README](../../README.md#chạy-thử-trên-máy-của-bạn) trước, để máy chủ và web đang chạy.

## Linh kiện

| Linh kiện | Thiếu thì sao |
| :--- | :--- |
| ESP32 DevKit (ESP32-WROOM-32) hoặc ESP32-S3 DevKitC-1, cáp USB có dây dữ liệu | Bắt buộc |
| Cảm biến SHT30 hoặc SHT40, hay [Arduino Nano giả lập SHT40](../../tools/sht40_emulator/README.md) | Bắt buộc, không có thì thiết bị không gửi số liệu |
| Đồng hồ DS3231 kèm pin CR2032 | Phải nối vào mạng có Internet để lấy giờ |
| Thẻ MicroSD (FAT32) và module đọc thẻ | Mất mạng chỉ giữ được 30 phút số liệu, và mất hết nếu mất điện |
| Màn hình OLED SSD1306, ba nút bấm, relay và còi | Vẫn đo và gửi được, nhưng không có hiển thị, nút bấm và báo động tại chỗ. Khi thử nghiệm có thể [thay relay và còi bằng đèn LED](../01_technical_dossier/04_hardware_wiring.md#4-nối-relay-và-còi) |
| Pin 18650 và mạch sạc | Mất điện là thiết bị tắt. Repo chưa có sơ đồ cấp điện từ pin, nên khi dựng lại cứ cấp điện qua USB |

Giá và thông số nằm trong [danh mục vật tư](../01_technical_dossier/02_bom_hardware_selection.md).

## Bước 1: Đấu dây

Rút cáp USB trước khi cắm dây. Nối theo [bảng gán chân](../01_technical_dossier/04_hardware_wiring.md#2-bảng-gán-chân), nhìn đúng cột của loại chip vì ESP32 và ESP32-S3 dùng chân khác nhau. Lắp cảm biến trước, chạy được rồi hãy thêm từng linh kiện khác.

![Mạch ESP32 đang chạy với DS3231, OLED và MicroSD](../images/device_closeup.jpg)

Ba chỗ dễ nhầm:

- Cảm biến, DS3231 và OLED dùng chung hai dây SDA, SCL. Nối cả ba vào cùng hai hàng trên breadboard.
- Module MicroSD ghi `3V3` thì chỉ cấp 3,3V, đừng cắm vào 5V.
- Mọi linh kiện phải chung GND với board.

Tên từng linh kiện trong ảnh và cách nối relay, còi nằm trong [tài liệu đấu dây](../01_technical_dossier/04_hardware_wiring.md#3-ảnh-mạch-đã-lắp).

Nếu có nối mạch đo pin, thêm dòng `-D GSP_BATTERY_CONNECTED=1` vào `build_flags` ở bước 2.

## Bước 2: Khai báo loại chip và cảm biến

Cài [VS Code](https://code.visualstudio.com/) và tiện ích [PlatformIO](https://platformio.org/install/ide?install=vscode), rồi mở thư mục `firmware`. Trong file `platformio.ini`, sửa hai chỗ:

| Dòng | Giá trị | Mặc định |
| :--- | :--- | :--- |
| `default_envs` | `esp32dev` cho ESP32, `esp32s3` cho ESP32-S3 | `esp32s3` |
| `build_flags` ở mục `[env]` | `-D SENSOR_TYPE_SHT30` hoặc `-D SENSOR_TYPE_SHT40` | `-D SENSOR_TYPE_SHT40` |

## Bước 3: Nạp chương trình

Cắm board vào máy tính. Board ESP32-S3 có hai cổng USB thì cắm vào cổng ghi `UART` hoặc `COM`, vì các dòng thông báo chỉ ra ở cổng này.

Bấm **Upload and Monitor** trong PlatformIO, hoặc mở terminal của PlatformIO tại thư mục `firmware` và chạy:

```bash
pio run --target upload --target monitor
```

Nạp xong, cửa sổ Serial Monitor hiện `=== GSP EDGE NODE STARTING ===`. Gõ `STATUS` rồi Enter để xem linh kiện nào đã nhận. Chữ có thể không hiện ra khi gõ, cứ gõ tiếp.

## Bước 4: Chỉnh giờ cho DS3231

Module mới mua thường chưa có giờ đúng. Thiết bị dùng giờ UTC, nên lấy số giây UTC hiện tại trên máy tính:

macOS, Linux:

```bash
date +%s
```

Windows PowerShell:

```powershell
[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
```

Gõ ngay kết quả vào Serial Monitor, ví dụ `TIME 1798164000`. Thấy `[RTC SET OK]` là được, và dòng cuối trên màn hình OLED đổi từ `NTP` hoặc `RTC INVALID` sang `RTC`. Không dùng DS3231 thì bỏ qua bước này.

## Bước 5: Đăng ký thiết bị với máy chủ

Lần chạy đầu tiên, board tự tạo một cặp khóa để ký số liệu. Máy chủ cần biết khóa công khai thì mới nhận ra thiết bị. Làm bước này **trước khi nối Wi-Fi**, vì bản ghi gửi sớm hơn sẽ mang nhãn `TAMPERED` vĩnh viễn.

1. Gõ `PUBKEY` trong Serial Monitor.
2. Chép từ dòng `-----BEGIN PUBLIC KEY-----` đến dòng `-----END PUBLIC KEY-----` vào file `device_public.pem` ở thư mục gốc của dự án. Lẫn mốc thời gian ở đầu dòng cũng không sao.
3. Mở terminal tại thư mục gốc và chạy lệnh dưới đây.

macOS, Linux:

```bash
docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01 < device_public.pem
```

Windows PowerShell:

```powershell
Get-Content device_public.pem | docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01
```

Kết quả đúng là `Đã đăng ký public key cho thiết bị GSP-TRUCK-01.` Nếu trước đó bạn đã chạy phần mềm mô phỏng, lệnh sẽ báo `đang dùng một khóa khác`; xem [cách chuyển thiết bị](simulator_and_docker.md#chuyển-giữa-mô-phỏng-và-mạch-thật).

Nạp lại chương trình hoặc đổi Wi-Fi không làm mất khóa. Lệnh `pio run -t erase` thì có, khi đó phải đăng ký lại.

## Bước 6: Nối Wi-Fi

Board chưa có Wi-Fi sẽ tự phát mạng `GSP-ESP32-XXXX`, không có mật khẩu. Chọn một trong ba cách:

| Cách nối | Khi nào dùng | Làm gì |
| :--- | :--- | :--- |
| Chung Wi-Fi (Option 1) | Máy tính và board dùng chung router hoặc hotspot điện thoại | Làm theo các bước bên dưới, chọn Option 1. Board tự tìm địa chỉ máy tính |
| Máy tính phát Wi-Fi (Option 2) | Mạng trường chặn các máy nhìn thấy nhau | Bật hotspot trên máy tính, làm theo các bước bên dưới, chọn Option 2 |
| Nối thẳng (Option 3) | Không có mạng nào | Cho máy tính chạy Docker vào `GSP-ESP32-XXXX` là xong. Máy tính phải là thiết bị đầu tiên nối vào, và board cần DS3231 đã chỉnh giờ |

Với Option 1 và 2:

1. Dùng điện thoại hoặc máy tính vào mạng `GSP-ESP32-XXXX`, mở <http://192.168.4.1>.
2. Chọn Option, chọn Wi-Fi và nhập mật khẩu. ESP32 chỉ bắt được Wi-Fi 2.4 GHz.
3. Bấm **LƯU CẤU HÌNH**, rồi bấm **KHỞI ĐỘNG LẠI**.
4. Cho máy tính quay về mạng đã chọn.

Mở <http://localhost:5173>. Web hiện `Online` và mỗi 10 giây có một bản ghi `Verified` là xong.

Board vào được Wi-Fi mà web vẫn `Offline` thì kiểm tra tường lửa của máy tính, cần cho phép cổng 1883 (TCP) và 8888 (UDP).

## Các nút trên thiết bị

| Nút | Tác dụng |
| :--- | :--- |
| BTN1 | Đổi trang màn hình |
| BTN2 | Tắt còi |
| BTN3 | Giả lập 9,5°C trong 15 giây để thử báo động |
| BOOT, nhấn nhanh | Ngắt hoặc nối lại Wi-Fi, dùng để thử mất mạng |
| BOOT, giữ 5 giây | Xóa Wi-Fi đã lưu và quay lại bước 6 |

Lỗi thường gặp nằm trong [hồ sơ bàn giao](../02_testing_and_handover/handover_dossier.md#5-xử-lý-sự-cố-thường-gặp).
