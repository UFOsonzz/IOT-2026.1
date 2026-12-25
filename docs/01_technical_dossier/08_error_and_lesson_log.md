# Nhật ký lỗi và bài học kinh nghiệm

Ghi nhận các sự cố kỹ thuật thực tế và giải pháp xử lý theo từng sprint.

---

## 1. Giai đoạn chạy thông luồng (Sprint 0)

| Mã lỗi | Hiện tượng | Nguyên nhân | Cách khắc phục | Bài học |
| :--- | :--- | :--- | :--- | :--- |
| **ERR-01** | ESP32 không tìm thấy Backend qua UDP Discovery | Backend chưa mở UDP listener cổng 8888 | Thêm `UdpDiscoveryProtocol` trong `backend/app/main.py`, mở cổng `8888/udp` trong `docker-compose.yml` | Luôn kiểm thử hai đầu Client và Server cho các giao thức tự tìm kiếm |
| **ERR-02** | Khởi động Docker báo lỗi xác thực TimescaleDB | Mật khẩu trong `.env.example` lệch với cấu hình mặc định | Đồng bộ mật khẩu `gsp_pass` cho `.env.example`, `docker-compose.yml` và `db.py` | Biến môi trường phải thống nhất xuyên suốt mọi dịch vụ |
| **ERR-03** | Lệch mã băm SHA-256 giữa C++ và Python | Định dạng số thực khác nhau khi ghép chuỗi băm | Thống nhất Canonical String định dạng `%.2f` cố định 2 chữ số thập phân | Băm trên chuỗi chuẩn hóa cố định, không băm JSON thô |

---

## 2. Giai đoạn cảm biến thực và phần cứng (Sprint 1)

| Mã lỗi | Hiện tượng | Nguyên nhân | Cách khắc phục | Bài học |
| :--- | :--- | :--- | :--- | :--- |
| **ERR-04** | Xung đột bus I2C giữa OLED, cảm biến và RTC | Task OLED cập nhật 500ms trùng thời điểm đọc cảm biến và RTC mỗi 2s | Tuần tự hóa truy cập bus I2C trong `PeripheralManager`, tránh gọi chồng chéo | Khi nhiều module dùng chung một bus I2C cần kiểm soát thời điểm và trạng thái bận |
| **ERR-05** | Nhận diện sai và nhảy phím khi bấm nút | Độ nảy cơ học của tiếp điểm nút bấm vật lý | Bổ sung bộ lọc Debounce 35ms và cờ khóa chống lặp khi giữ nút | Mọi nút bấm phần cứng đều phải có debounce xử lý rung phím |
| **ERR-06** | Sai số liệu nhiệt ẩm khi đổi sang SHT40 | SHT40 dùng lệnh đo 0xFD và công thức độ ẩm khác SHT30 | Bổ sung hàm `decodeSht40`, macro trong `app_config.h` và cờ biên dịch trong `platformio.ini` | Tách hàm giải mã theo Datasheet từng linh kiện, quản lý bằng build flags |
| **ERR-07** | Lỗi chân GPIO khi chuyển sang ESP32-S3 | ESP32-S3 không có chân GPIO34 và chân I2C mặc định khác Classic | Định nghĩa pinout theo macro `CONFIG_IDF_TARGET_ESP32S3` trong `app_config.h` | Quản lý chân cắm tập trung theo macro cấu hình chip mục tiêu |

---

## 3. Giai đoạn lưu đệm offline và chữ ký số (Sprint 2)

| Mã lỗi | Hiện tượng | Nguyên nhân | Cách khắc phục | Bài học |
| :--- | :--- | :--- | :--- | :--- |
| **ERR-08** | Gói tin gửi lúc mạng vừa rớt có thể mất mà firmware vẫn coi là đã gửi | `PubSubClient` chỉ publish được QoS 0, trong khi API spec quy định QoS 1 | Chuyển sang thư viện `256dpi/MQTT`, chỉ coi là thành công khi nhận PUBACK | Kiểm tra thư viện có hỗ trợ đúng mức QoS đã thiết kế hay không |
| **ERR-09** | Flash ESP32 Classic lên 94.6% sau khi thêm thư viện SD | Bảng phân vùng mặc định chỉ dành 1.25 MB cho ứng dụng | Dùng `min_spiffs.csv` (1.9 MB); vị trí NVS không đổi nên giữ được cấu hình WiFi | Theo dõi dung lượng Flash ở mỗi lần thêm thư viện |
| **ERR-10** | Cảnh báo có thể bị lưu trùng khi gửi lại | QoS 1 đảm bảo nhận ít nhất một lần, bảng `alerts` chưa khử trùng lặp | `insert_alert` bỏ qua bản ghi trùng `(device_id, seq_no, ts_rtc)` | Bên nhận phải xử lý được bản tin lặp khi dùng QoS 1 |
| **ERR-11** | Backend chấp nhận gói tin giả nếu kẻ tấn công tính lại SHA-256 | Hàm xác thực dummy chấp nhận mọi chuỗi dài từ 64 ký tự | Xác thực ECDSA thật bằng public key trong bảng `devices` | Mã băm chỉ phát hiện lỗi truyền, chữ ký mới chứng minh nguồn gốc |
| **ERR-12** | Bản ghi hợp lệ bị thay bằng bản lỗi khi mất điện lúc đang ghi thẻ | Dòng CSV bị cắt giữa chữ ký vẫn đọc được, gửi lên trước và chiếm khóa chính của bản ghi nguyên vẹn | Kiểm tra độ dài chữ ký theo cấu trúc DER, bỏ qua dòng bị cắt; test cắt dòng tại từng byte | Test mất điện phải thử mọi vị trí cắt, không chỉ một vị trí |
| **ERR-13** | Thẻ đầy hoặc có sector hỏng làm việc đẩy bù lặp lại hoặc đứng yên | Lỗi ghi offset dẫn tới gắn lại thẻ và đọc offset cũ; lỗi đọc luôn dừng tại cùng một vị trí | Giữ offset trên RAM khi không ghi được; bỏ qua vùng hỏng sau 3 lần đọc lại | Tách lỗi ghi khỏi lỗi đọc: thẻ không ghi được vẫn còn dữ liệu cần gửi |

---

## 4. Giai đoạn cảnh báo Telegram và báo cáo (Sprint 3)

| Mã lỗi | Hiện tượng | Nguyên nhân | Cách khắc phục | Bài học |
| :--- | :--- | :--- | :--- | :--- |
| **ERR-14** | Kết nối CSDL tăng dần khi người dùng bỏ dở việc tải CSV | Generator đọc CSDL không được đóng ngay khi trình duyệt ngắt kết nối | `ExportResponse` luôn đóng con trỏ CSDL khi kết thúc; thêm test ngắt giữa chừng | Tài nguyên mở trong luồng streaming phải được đóng tường minh |
| **ERR-15** | Đẩy bù nhiều đợt quá nhiệt nhưng Telegram chỉ báo đợt đầu | Cooldown tính theo thời điểm nhận, trong khi dữ liệu tồn đến trong vài giây | Gộp vi phạm gửi trễ thành một tin tóm tắt có nhiệt độ thấp nhất và cao nhất | Phân biệt thời điểm đo với thời điểm nhận khi xử lý dữ liệu đẩy bù |
| **ERR-16** | Mất cảnh báo khi Internet gián đoạn vài chục giây | Chỉ thử lại 3 lần, mà bản tin MQTT đã được xác nhận nên không đến lại | Thử lại tới 1 giờ, khoảng chờ tăng dần | Bên đã xác nhận bản tin phải tự chịu trách nhiệm giao tới đích |
