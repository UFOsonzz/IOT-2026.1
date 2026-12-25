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
| **Relay / Còi báo** | IN / Anode | **GPIO26** | **GPIO7** | Mức HIGH kích hoạt còi/đèn |
| **Đo điện áp pin** | Cầu phân áp | **GPIO34** | **GPIO1** | Cầu phân áp 2 trở 100kΩ, tụ 100nF |
| **Module MicroSD (SPI)** | VCC | 5V hoặc 3V3 | 5V hoặc 3V3 | Theo module: loại có IC ổn áp dùng 5V, loại không có dùng 3V3 |
| | GND | GND | GND | Nối chung GND |
| | CS | **GPIO5** | **GPIO10** | Chọn chip |
| | SCK | **GPIO18** | **GPIO12** | Xung nhịp SPI 4 MHz |
| | MISO | **GPIO19** | **GPIO13** | Dữ liệu thẻ → MCU |
| | MOSI | **GPIO23** | **GPIO11** | Dữ liệu MCU → thẻ |
| **LED trạng thái** | Tích hợp | **GPIO2** | **GPIO2** | Báo trạng thái hoạt động |

> **Cấu hình phần mềm:** SHT30 và SHT40 dùng chung sơ đồ chân I2C. Chọn cảm biến qua `build_flags` trong `firmware/platformio.ini` (`-D SENSOR_TYPE_SHT40` hoặc `-D SENSOR_TYPE_SHT30`).

---

## 3. Sơ đồ khối ngoại vi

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

## 4. Mạch đo điện áp pin

Điện áp pin 3.7V đến 4.2V đi qua cầu phân áp chia đôi trước khi vào chân ADC:

```text
Cực dương Pin (+) ---- [ Trở R1: 100 kΩ ] ----+---- [ Trở R2: 100 kΩ ] ---- GND
                                              |
                                              +---- [ Tụ 100 nF ] --------- GND
                                              |
                                     GPIO34 (Classic) / GPIO1 (S3)
```

Bật cờ `GSP_BATTERY_CONNECTED=1` trong `firmware/platformio.ini` khi kết nối mạch đo pin.

---

## 5. Thẻ MicroSD lưu đệm offline

- Định dạng thẻ **FAT32**, dây nối SPI ngắn hơn 15 cm. Dữ liệu ghi vào file `/gsp_buffer.csv`.
- Firmware không xóa bản ghi trên thẻ để đối chiếu với CSDL. Khi mất mạng liên tục, chu kỳ 10 giây/bản ghi tạo khoảng 2.6 MB/ngày.
- Thiếu thẻ hoặc rút thẻ khi đang chạy: firmware thử gắn lại mỗi 15 giây, trong lúc đó giữ tối đa 180 bản ghi (30 phút) trên RAM. Các bản ghi này mất nếu mất điện.
