# Báo cáo tiến độ dự án

Cập nhật kết quả thực tế, sự cố kỹ thuật và kế hoạch theo từng Sprint.

---

## Sprint 0: Walking Skeleton

**Thời gian:** Tuần 2 đến Tuần 7  
**Mục tiêu:** Xây dựng khung chạy thông End-to-End từ thiết bị biên đến Web Dashboard bằng dữ liệu giả lập.

### Kết quả đạt được

| Lớp | Thành phần | Kết quả |
| :--- | :--- | :--- |
| **Firmware** | `main.cpp`, `wifi_manager` | FreeRTOS dual-core: Core 0 đọc cảm biến giả lập và băm SHA-256; Core 1 quản lý WiFi, MQTT, LWT |
| **Infra** | `docker-compose.yml`, `init.sql`, `mosquitto.conf` | 4 container Docker chạy ổn định; kích hoạt Hypertable và Trigger bất biến trên TimescaleDB |
| **Backend** | `main.py`, `db.py`, `mqtt_worker.py` | FastAPI xử lý 4 topic MQTT, xác thực SHA-256, phân trang con trỏ, WebSocket, UDP Discovery |
| **Frontend** | `App.tsx`, TypeScript | Dashboard thời gian thực, bảng nhật ký đo, nhấp nháy cảnh báo và kiểm toán chuỗi băm |
| **Simulator** | `dummy_simulator.py`, `gui_simulator.py` | Kiểm thử thành công 5 kịch bản: Normal, Alert, Sync, Tamper, LWT |
| **Docs** | Technical Dossier và PM docs | Hoàn thành bộ hồ sơ kiến trúc, sơ đồ đấu nối, lược đồ CSDL và kế hoạch kiểm thử |

### Sự cố kỹ thuật đã xử lý

| Mã | Hiện tượng | Nguyên nhân | Cách khắc phục |
| :--- | :--- | :--- | :--- |
| ERR-01 | UDP Discovery không phản hồi | Backend chưa mở listener cổng 8888 | Bổ sung `UdpDiscoveryProtocol` và mở port `8888:8888/udp` trong Docker |
| ERR-02 | Lỗi xác thực TimescaleDB | Mật khẩu lệch giữa `.env.example` và mã nguồn | Đồng bộ mật khẩu `gsp_pass` cho toàn bộ hệ thống |
| ERR-03 | Lệch mã băm SHA-256 | Định dạng số thực khác nhau giữa C++ và Python | Chuẩn hóa Canonical String định dạng `%.2f` cố định 2 chữ số thập phân |

---

## Sprint 1: Cảm biến thực I2C và Mạch phần cứng

**Thời gian:** Tuần 8  
**Mục tiêu:** Tích hợp phần cứng thực tế gồm SHT30/SHT40, RTC DS3231, OLED SSD1306 và ngắt GPIO cho nút bấm trên cả ESP32 Classic và ESP32-S3.

### Kết quả đạt được

| PBI | Hạng mục | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :--- |
| PBI-01 | Tích hợp SHT30 và SHT40 qua I2C | ✅ Done | Đọc địa chỉ 0x44, kiểm tra CRC-8, cấu hình linh hoạt qua `platformio.ini` |
| PBI-02 | Tích hợp RTC DS3231 qua I2C | ✅ Done | Đọc timestamp UTC từ địa chỉ 0x68, kiểm tra cờ OSF và định dạng BCD |
| PBI-03 | Màn hình OLED SSD1306 | ✅ Done | Hiển thị 2 trang: Thông số vi khí hậu và Trạng thái mạng; chuyển trang qua nút bấm |
| PBI-04 | Ngắt GPIO cho 3 nút bấm | ✅ Done | Bắt ngắt kèm Debounce 35ms: BTN1 đổi trang, BTN2 tắt còi, BTN3 giả lập quá nhiệt 9.5°C |

- **Phần cứng thực tế:** Mạch chạy ổn định trên cả ESP32 Classic và ESP32-S3 DevKit.
- **Giao tiếp I2C:** 3 module (SHT30/SHT40, DS3231, SSD1306) dùng chung 1 bus I2C không xung đột địa chỉ.
- **Luồng dữ liệu:** Gói tin đo từ cảm biến thực gửi lên Backend, vượt qua kiểm tra CRC-8 và SHA-256, hiển thị thời gian thực trên Web.

### Sự cố kỹ thuật đã xử lý

| Mã | Hiện tượng | Nguyên nhân | Cách khắc phục |
| :--- | :--- | :--- | :--- |
| ERR-04 | Xung đột bus I2C | Task OLED 500ms trùng thời điểm đọc cảm biến và RTC mỗi 2s | Tuần tự hóa truy cập bus I2C trong `PeripheralManager` |
| ERR-05 | Rung phím cơ học | Tiếp điểm nút bấm bị dội cơ học | Thêm bộ lọc Debounce 35ms và cờ khóa trạng thái chống lặp khi giữ phím |
| ERR-06 | Sai số liệu SHT40 | SHT40 dùng lệnh đo 0xFD và công thức độ ẩm khác SHT30 | Bổ sung hàm `decodeSht40` và cấu hình cờ chọn cảm biến trong `platformio.ini` |
| ERR-07 | Lỗi chân trên ESP32-S3 | ESP32-S3 không có GPIO34 và chân I2C mặc định khác Classic | Tách pinout theo macro `CONFIG_IDF_TARGET_ESP32S3` trong `app_config.h` |

### Đánh giá và Kế hoạch tiếp theo

- **Tiến độ:** ✅ Hoàn thành 100% mục tiêu Sprint 1, nghiệm thu đạt yêu cầu trên phần cứng thật.
- **Kế hoạch Sprint 2:** Triển khai lưu trữ đệm ra thẻ MicroSD khi mất mạng và chữ ký số ECDSA thật.

---

## Sprint 2: Lưu đệm offline và bảo mật

**Cập nhật:** 2026-12-24  
**Mục tiêu:** Không mất dữ liệu khi mất mạng hoặc mất điện; chứng minh nguồn gốc từng bản ghi bằng chữ ký ECDSA thật.

### Kết quả đạt được

| PBI | Hạng mục | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :--- |
| PBI-05 | Đọc ghi thẻ MicroSD | ✅ Done | File CSV chỉ ghi thêm, tự sửa dòng ghi dở do mất điện, tự gắn lại thẻ |
| PBI-06 | Auto-Sync khi có mạng lại | ✅ Done | QoS 1 thật, offset chỉ tăng sau PUBACK, gói thời gian thực được ưu tiên |
| PBI-07 | Lưu `seq_no` vào bộ nhớ | ✅ Done | Ghi NVS trước khi dùng để không dùng lại số cũ sau khi mất điện |
| PBI-08 | Ký số ECDSA secp256r1 thật | ✅ Done | Khóa sinh trên chip, lệnh Serial `PUBKEY` chỉ in public key |
| PBI-09 | Backend xác thực ECDSA thật | ✅ Done | Xác thực bằng public key trong CSDL, có lệnh đăng ký khóa |

### Giới hạn đã biết

- Bản ghi đang chờ PUBACK chỉ nằm trên RAM. Mất điện đúng lúc đó làm mất tối đa các bản ghi trong hàng đợi (thường là 1); khoảng trống `seq_no` cho biết số bản ghi bị mất.
- Mất mạng đồng thời không có thẻ nhớ: giữ được 32 bản ghi, sau đó bỏ bản ghi mới.
- Private key trong NVS chưa được mã hóa (RR-06). Bản tin giả có thể chiếm chỗ bản ghi thật khi Broker còn cho kết nối ẩn danh (RR-08).
- Số dòng CSV có thể nhiều hơn số bản ghi `is_backfill = true` vài dòng: Broker đã nhận bản tin nhưng PUBACK bị mất, nên bản đẩy bù bị khử trùng lặp.

### Đánh giá và Kế hoạch tiếp theo

- **Tiến độ:** ✅ Hoàn thành PBI-05 đến PBI-09, nghiệm thu đạt yêu cầu trên cả ESP32 Classic và ESP32-S3.
- **Kế hoạch Sprint 3:** Cảnh báo Telegram, ghi `audit_logs`, lọc theo thời gian (TV2); biểu đồ chuỗi thời gian, xuất CSV và bộ lọc lịch sử (TV3).
- **Rủi ro còn lại:** RR-08 được giảm khi bật xác thực Mosquitto (PBI-16, Sprint 4).

---

## Sprint 3: Cảnh báo Telegram và báo cáo

**Cập nhật:** 2026-12-24  
**Mục tiêu:** Báo sự cố tới điện thoại người quản lý; cung cấp biểu đồ, bộ lọc và file báo cáo cho thanh tra GSP.

### Kết quả đạt được

| PBI | Hạng mục | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :--- |
| PBI-10 | Telegram Bot cảnh báo | ✅ Done | Gửi trên luồng riêng, gộp tin lặp, thử lại khi lỗi mạng; có lệnh kiểm tra cấu hình |
| PBI-11 | Ghi nhật ký vào `audit_logs` | ✅ Done | Giả mạo, vi phạm ngưỡng, kết nối và ngắt kết nối |
| PBI-12 | API lọc theo thời gian | ✅ Done | `from`, `to` kết hợp được với phân trang con trỏ |
| PBI-13 | Biểu đồ chuỗi thời gian | ✅ Done | Ba đồ thị dùng chung trục thời gian, viết bằng SVG, không thêm thư viện |
| PBI-14 | Xuất báo cáo CSV | ✅ Done | Backend xuất theo luồng; kiểm tra lại được chữ ký từ file |
| PBI-15 | Phân trang và bộ lọc lịch sử | ✅ Done | Chọn thiết bị, khoảng thời gian, số dòng và trang |

### Giới hạn đã biết

- Biểu đồ chỉ vẽ các bản ghi của trang đang xem, tối đa 500 điểm (khoảng 83 phút với chu kỳ 10 giây).
- Kênh `alert` không có chữ ký. Khi Broker còn cho kết nối ẩn danh, kẻ tấn công trong mạng có thể gửi cảnh báo giả cho một thiết bị có thật (RR-09).
- Cảnh báo đang chờ gửi nằm trên RAM; Backend dừng đột ngột thì tin đó mất, nhưng bảng `alerts` và `audit_logs` vẫn đủ.

### Đánh giá và Kế hoạch tiếp theo

- **Tiến độ:** ✅ Hoàn thành PBI-10 đến PBI-15, nghiệm thu trên mạch thật và bot Telegram thật.
- **Kế hoạch Sprint 4:** Kiểm thử 3 mức, 4 kịch bản bất lợi, tự chấm rubric và xác thực Mosquitto.

---

## Sprint 4: Bảo mật hạ tầng và kiểm thử

**Cập nhật:** 2026-12-25  
**Mục tiêu:** Kiểm thử toàn bộ hệ thống, tự chấm theo rubric khi còn thời gian khắc phục.

| PBI | Hạng mục | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :--- |
| PBI-16 | Xác thực Mosquitto | 📋 Planned | Broker còn cho kết nối ẩn danh, kênh MQTT chưa mã hóa |
| PBI-17 | Kiểm thử 3 mức | ✅ Done | Kết quả tại `test_plan_and_report.md` |
| PBI-18 | Kiểm thử 4 kịch bản bất lợi | ✅ Done | Nhóm chạy trên mạch thật |
| PBI-19 | Bản tự đánh giá Rubric | ✅ Done | Tự chấm 80/100, xem `rubric_self_assessment.md` |

### Việc rút ra từ bản tự chấm

- Tổng điểm tự chấm là 80/100, trong đó điểm báo cáo và trình bày là tạm tính cho tới Sprint 6.
- Cần nhật ký công việc và đánh giá chéo để thể hiện đóng góp của từng thành viên, vì trưởng nhóm đang commit thay cả nhóm.
- PBI-16 và đợt vận hành 7 ngày (PBI-20) quyết định mức điểm của tiêu chí nặng nhất, xây dựng hệ thống (35 điểm).

---

## Sprint 6: Bàn giao và bảo vệ

**Cập nhật:** 2026-12-26  
**Mục tiêu:** Hoàn tất báo cáo, video demo và bàn giao hệ thống.

| PBI | Hạng mục | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :--- |
| PBI-22 | Kiểm thử bàn giao chéo | 📋 Planned | Chưa có nhóm khác dựng lại hệ thống |
| PBI-23 | Báo cáo hoàn chỉnh | ✅ Done | [final_report.pdf](../05_final_report/final_report.pdf), 51 trang |
| PBI-24 | Video demo dự phòng | ✅ Done | [Google Drive](https://drive.google.com/drive/folders/10hPGyCS2yaN1mbGYFDPPzhpIhZmluPCI), 12 phút 44 giây, quay trên mạch thật |
| PBI-25 | Thu hồi mật khẩu mặc định | 📋 Planned | `docker-compose.yml` còn giá trị mặc định |

### Phần mềm bổ sung

- Phát hiện mất tín hiệu cảm biến và khoảng `seq_no` bị thiếu, báo lên Web; lỗi cảm biến báo thêm qua Telegram.
- Thiết kế lại Web Dashboard, đưa cảnh báo và nhiệt độ hiện tại lên đầu trang.

### Việc còn tồn đọng

- PBI-16 (Sprint 4) và đợt vận hành 7 ngày PBI-20, PBI-21 (Sprint 5) chưa làm.
- 61 bản ghi thiếu trong số liệu ngày 25/12 là do nhóm rút điện lúc đang code thử, khi bản ghi còn nằm trong RAM; không phải lỗi còn tồn đọng. Xem [kết quả Sprint 6](../02_testing_and_handover/test_plan_and_report.md#kết-quả-sprint-6-2026-12-25-commit-d812bed).
