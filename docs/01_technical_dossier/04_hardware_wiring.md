# Sơ đồ đấu nối phần cứng

Áp dụng cho ESP32 Classic và ESP32-S3. Hỗ trợ cảm biến SHT30/SHT40 và RTC DS3231.

---

## 1. Nguyên tắc an toàn

1. Ngắt nguồn USB trước khi cắm hoặc rút dây nối.
2. Kiểm tra đúng ký hiệu chân trên bo mạch: 3V3, GND, số hiệu GPIO.
3. Cấp nguồn 3.3V cho SHT30/SHT40, DS3231, OLED; nối chung toàn bộ mass GND.

---

## 2. Bảng gán chân

| Thiết bị / Chức năng | Chân module | ESP32 Classic | ESP32-S3 | Ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| **Cảm biến SHT30 / SHT40** | VCC | 3V3 | 3V3 | Nguồn 3.3V |
| | GND | GND | GND | Nối chung GND |
| | SDA | **GPIO21** | **GPIO8** | Chung bus I2C với OLED và RTC |
| | SCL | **GPIO22** | **GPIO9** | Chung bus I2C với OLED và RTC |
| **RTC DS3231** | VCC | 3V3 | 3V3 | Lắp pin CR2032 dự phòng |
| | GND | GND | GND | Nối chung GND |
| | SDA | **GPIO21** | **GPIO8** | Chung bus I2C |
| | SCL | **GPIO22** | **GPIO9** | Chung bus I2C |
| | SQW | **GPIO27** | **GPIO6** | Ngắt xung nhịp 1Hz |
| **Màn hình OLED SSD1306** | VCC / VDD | 3V3 | 3V3 | Nguồn 3.3V |
| | GND | GND | GND | Nối chung GND |
| | SDA | **GPIO21** | **GPIO8** | Chung bus I2C |
| | SCL / SCK | **GPIO22** | **GPIO9** | Chung bus I2C |
| **Nút bấm BTN1** | Chân tín hiệu | **GPIO32** | **GPIO4** | Đổi trang OLED; chân kia nối GND |
| **Nút bấm BTN2** | Chân tín hiệu | **GPIO33** | **GPIO5** | Tắt còi báo; chân kia nối GND |
| **Nút bấm BTN3** | Chân tín hiệu | **GPIO25** | **GPIO15** | Giả lập quá nhiệt 9.5°C; chân kia nối GND |
| **Nút BOOT** | Tích hợp | **GPIO0** | **GPIO0** | Nhấn ngắn (dưới 1 giây) để ngắt hoặc nối lại WiFi; giữ 5 giây để reset cấu hình WiFi |
| **Relay** | VCC | Nguồn 5V | Nguồn 5V | Nên dùng nguồn 5V riêng, xem mục 4 |
| | GND | GND | GND | Nối chung GND với board |
| | IN | **GPIO26** | **GPIO7** | Mức HIGH kích hoạt còi/đèn |
| **Đo điện áp pin** | Cầu phân áp | **GPIO34** | **GPIO1** | Cầu phân áp 2 trở 100kΩ, tụ 100nF |
| **Module MicroSD (SPI)** | VCC | 3V3 hoặc 5V | 3V3 hoặc 5V | Theo chữ in trên module: ghi `3V3` (như loại trong ảnh) thì chỉ nối 3V3; loại có IC ổn áp, ghi `5V` hoặc `VCC 5V`, thì nối 5V |
| | GND | GND | GND | Nối chung GND |
| | CS | **GPIO5** | **GPIO10** | Chọn chip |
| | SCK / CLK | **GPIO18** | **GPIO12** | Xung nhịp SPI 4 MHz |
| | MISO | **GPIO19** | **GPIO13** | Dữ liệu thẻ → MCU |
| | MOSI | **GPIO23** | **GPIO11** | Dữ liệu MCU → thẻ |
| **LED trạng thái** | Chân dài (+) | **GPIO2** | **GPIO2** | ESP32 DevKit V1 có sẵn LED ở chân này. ESP32-S3 DevKitC-1 thì không, phải gắn LED ngoài: GPIO2, điện trở 220Ω đến 1kΩ, LED, GND |

> **Cấu hình phần mềm:** SHT30 và SHT40 dùng chung sơ đồ chân I2C. Chọn cảm biến qua `build_flags` trong `firmware/platformio.ini` (`-D SENSOR_TYPE_SHT40` hoặc `-D SENSOR_TYPE_SHT30`).

> **Thứ tự chân:** Các module cùng loại có thể xếp chân khác nhau, ví dụ OLED có loại `GND VCC SCL SDA`, có loại `VCC GND SCL SDA`. Nối theo chữ in trên module, không theo vị trí.

---

## 3. Ảnh mạch đã lắp

![Mạch ESP32 đang chạy với DS3231, OLED và MicroSD](../images/device_closeup.jpg)

| Vị trí trong ảnh | Linh kiện |
| :--- | :--- |
| Bên trái, có đèn đỏ | Đồng hồ DS3231 |
| Giữa, phía sau | Board ESP32-S3 (N16R8), cấp điện qua USB |
| Giữa, phía trước | Màn hình OLED, đang hiện trang 1 |
| Bên phải | Module MicroSD đã cắm thẻ |
| Phía sau, bên phải | Nút bấm và LED |

Đọc nhanh màn hình trong ảnh:

- `Bat : N/A (USB only)`: chưa bật mạch đo pin, đây là trạng thái mặc định.
- `Alarm: 0`: nhiệt độ trong ngưỡng.
- `RTC` ở dòng cuối: giờ đang lấy từ DS3231. Nếu ghi `NTP`, thiết bị đang phải lấy giờ từ Internet vì DS3231 chưa chỉnh giờ hoặc lỏng dây (xem [cách chỉnh giờ](../04_user_guides/hardware_setup.md#bước-4-chỉnh-giờ-cho-ds3231)).

Hai dây vàng, cam đi ra khỏi ảnh nối tới Arduino Nano đang giả lập cảm biến SHT40. Nano gắn vào đúng vị trí SDA, SCL của cảm biến thật; cách nối nằm trong [hướng dẫn riêng](../../tools/sht40_emulator/README.md).

Ảnh không có pin. Nhóm có sẵn relay và còi nhưng dùng đèn LED mô phỏng để mạch đỡ cồng kềnh; bản dùng thật nối theo mục 4. Màu dây trong ảnh không theo quy ước nào, đừng dùng để dò chân.

---

## 4. Nối relay và còi

Áp dụng cho module relay 1 kênh 5V kích mức HIGH và còi 5V trong [danh mục vật tư](02_bom_hardware_selection.md):

```text
Nguồn 5V (+) ----+---- VCC relay
                 |
                 +---- COM relay     NO relay ---- Còi (+)

GND chung -------+---- GND relay
                 +---- GND của ESP32
                 +---- Còi (-)

GPIO26 (Classic) / GPIO7 (S3) ---- IN relay
```

- Dùng chân `NO`, không dùng `NC`, để còi im khi không có cảnh báo.
- Relay và còi lấy điện từ nguồn 5V riêng. Lấy chung nguồn với board có thể làm sụt áp và khởi động lại ESP32.
- Kiểm tra: nhấn BTN3 hoặc gõ `TEST` trong Serial Monitor. Relay phải đóng và còi kêu trong 15 giây; BTN2 tắt còi.
- Còi kêu ngay khi vừa cấp điện thường là do chưa đọc được cảm biến. Xem lại dây SDA, SCL.

Chỉ cần thử nghiệm thì dùng đèn LED thay relay và còi: chân IN relay ở trên, điện trở 220Ω đến 1kΩ, LED, GND. Đèn sáng khi báo động, BTN2 tắt đèn. Không cần sửa firmware.

> Sơ đồ này vẽ theo thông số linh kiện trong danh mục vật tư, chưa có ảnh lắp thực tế để đối chiếu. Kiểm tra ký hiệu trên module của bạn trước khi cấp điện.

---

## 5. Sơ đồ khối ngoại vi

```mermaid
flowchart LR
    MCU["ESP32 / ESP32-S3"]
    SENSOR["SHT30 / SHT40 (0x44)"]
    RTC["DS3231 (0x68)"]
    OLED["OLED SSD1306 (0x3C)"]
    B1["BTN1: Đổi trang"]
    B2["BTN2: Tắt còi"]
    B3["BTN3: Giả lập 9.5°C"]
    ALARM["Relay / Còi báo"]
    SD["MicroSD"]

    MCU <-->|"I2C (SDA, SCL)"| SENSOR
    MCU <-->|"I2C (SDA, SCL)"| RTC
    MCU <-->|"I2C (SDA, SCL)"| OLED
    RTC -->|"SQW 1Hz"| MCU
    MCU <-->|"SPI (CS, SCK, MISO, MOSI)"| SD
    B1 --> MCU
    B2 --> MCU
    B3 --> MCU
    MCU -->|"Kích mức HIGH"| ALARM
```

---

## 6. Mạch đo điện áp pin

Điện áp pin 3.7V đến 4.2V đi qua cầu phân áp chia đôi trước khi vào chân ADC:

```text
Cực dương Pin (+) ---- [ Trở R1: 100 kΩ ] ----+---- [ Trở R2: 100 kΩ ] ---- GND
                                              |
                                              +---- [ Tụ 100 nF ] --------- GND
                                              |
                                     GPIO34 (Classic) / GPIO1 (S3)
```

Thêm `-D GSP_BATTERY_CONNECTED=1` vào `build_flags` trong `firmware/platformio.ini` khi kết nối mạch đo pin.

> Sơ đồ trên chỉ để **đo** pin. Tài liệu chưa có sơ đồ cấp điện từ pin (pin, mạch sạc, mạch tăng áp 5V, board). Khi dựng lại, cấp điện qua cổng USB và bỏ qua phần pin.

---

## 7. Thẻ MicroSD lưu đệm offline

- Định dạng thẻ **FAT32**, dây nối SPI ngắn hơn 15 cm. Dữ liệu ghi vào file `/gsp_buffer.csv`.
- Firmware không xóa bản ghi trên thẻ để đối chiếu với CSDL. Khi mất mạng liên tục, chu kỳ 10 giây/bản ghi tạo khoảng 2.6 MB/ngày.
- Thiếu thẻ hoặc rút thẻ khi đang chạy: firmware thử gắn lại mỗi 5 giây (thẻ vừa chạy tốt mà lỗi thì thử lại ngay sau 1 giây), trong lúc đó giữ tối đa 180 bản ghi (30 phút) trên RAM. Các bản ghi này mất nếu mất điện.
