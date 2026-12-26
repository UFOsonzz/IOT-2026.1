# Giả lập cảm biến SHT40 bằng Arduino Nano

Giữ một cảm biến thật ở đúng 2°C đến 8°C rất khó, muốn nó vượt ngưỡng đúng lúc còn khó hơn. Nhóm dùng một Arduino Nano đóng vai SHT40: vặn biến trở là đổi được nhiệt độ từ -5°C đến 15°C, đủ để thử cả mức an toàn, quá nóng và quá lạnh.

ESP32 đọc Nano giống hệt đọc cảm biến thật (cùng địa chỉ I2C `0x44`, cùng lệnh đo và mã kiểm lỗi), nên firmware không phải sửa gì.

![Nano giả lập SHT40 ở breadboard dưới, mạch ESP32 ở breadboard trên](../../docs/images/device_assembled.jpg)

## Cần có

- Arduino Nano (ATmega328P) và cáp USB
- Biến trở 10 kΩ
- Màn hình LCD 16x2, không bắt buộc, để xem số đang phát

## Nối dây

Rút cáp USB của cả hai board trước khi nối.

| Nano | Nối tới |
| :--- | :--- |
| A4 | SDA của ESP32: GPIO21 (Classic) hoặc GPIO8 (S3) |
| A5 | SCL của ESP32: GPIO22 (Classic) hoặc GPIO9 (S3) |
| GND | GND của ESP32 |
| A0 | Chân giữa của biến trở |
| 5V, GND | Hai chân ngoài của biến trở |

Hai board cấp điện riêng qua USB. **Không nối** chân 5V của Nano sang ESP32, và không gắn điện trở kéo SDA, SCL lên 5V, vì chân ESP32 chỉ chịu 3,3V.

Nếu dùng LCD (chế độ 4 bit):

| LCD | Nano |
| :--- | :--- |
| RS | D11 |
| E | D9 |
| D4, D5, D6, D7 | D6, D5, D4, D3 |
| RW, VSS | GND |
| VDD | 5V |

V0 chỉnh độ tương phản và A, K cấp đèn nền; nối theo hướng dẫn của loại LCD bạn có.

## Nạp chương trình

Mở thư mục `tools/sht40_emulator` bằng PlatformIO rồi bấm **Upload**, hoặc chạy tại thư mục này:

```bash
pio run --target upload
```

Nếu báo `not in sync`, sửa `board` trong `platformio.ini` thành `nanoatmega328new` rồi nạp lại.

## Dùng với ESP32

1. Tháo cảm biến SHT thật nếu đang gắn, vì hai bên trùng địa chỉ `0x44`.
2. Giữ `-D SENSOR_TYPE_SHT40` trong `firmware/platformio.ini` (mặc định). Nano không giả lập được SHT30.
3. Cấp điện cho Nano trước, sau đó tới ESP32.
4. Vặn biến trở. Màn hình của ESP32 và LCD phải hiện cùng nhiệt độ, có thể lệch vài giây vì ESP32 đọc mỗi 2 giây.

| Muốn thử | Vặn nhiệt độ tới |
| :--- | :--- |
| Bình thường | 2°C đến 8°C |
| Quá nóng | Trên 8°C |
| Quá lạnh | Dưới 2°C |

Độ ẩm chạy theo cùng biến trở, từ 20% đến 80%, không chỉnh riêng được.

## Giới hạn

- Số liệu là giả lập. Cách này kiểm tra được đường truyền và cảnh báo, không kiểm tra được độ chính xác của cảm biến.
- Nano chạy 5V còn đường I2C ở mức 3,3V, hơi thấp hơn mức ATmega328P yêu cầu. Mạch của nhóm chạy được; nếu ESP32 hay báo `[SHT40 ERROR]`, rút ngắn dây hoặc thêm mạch chuyển mức logic.
- Nano mất điện mà vẫn nối dây có thể làm cả đường I2C ngừng, kéo theo OLED và DS3231.
