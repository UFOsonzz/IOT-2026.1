# Hồ sơ bàn giao hệ thống

---

## 1. Khởi tạo và cài đặt

- **Môi trường Server và Web:** Chi tiết quy trình chạy 4 Docker container được mô tả tại [README.md](../../README.md).
- **Biên dịch Firmware:** Cấu hình chip (ESP32 Classic / ESP32-S3) và cảm biến (SHT30 / SHT40) được quản lý qua `firmware/platformio.ini`.

---

## 2. Tài liệu kỹ thuật tham chiếu

- Kiến trúc hệ thống 4 lớp: [03_system_architecture.md](../01_technical_dossier/03_system_architecture.md).
- Sơ đồ đấu nối và gán chân: [04_hardware_wiring.md](../01_technical_dossier/04_hardware_wiring.md).
- Báo cáo đồ án: [final_report.pdf](../05_final_report/final_report.pdf).
- Video demo trên mạch thật: [Google Drive](https://drive.google.com/drive/folders/10hPGyCS2yaN1mbGYFDPPzhpIhZmluPCI).

---

## 3. Danh sách thiết bị bàn giao

| Mã thiết bị | Tên thiết bị | Vị trí thử nghiệm | Vi điều khiển | Phiên bản Firmware |
| :--- | :--- | :--- | :--- | :--- |
| `GSP-TRUCK-01` | Thiết bị giám sát kho lạnh | Thùng bảo quản vaccine | ESP32 / ESP32-S3 | v1.2.0-sprint2 |

---

## 4. Hướng dẫn vận hành

1. **Giám sát dữ liệu:** Mở trình duyệt tại `http://localhost:5173`. Trạng thái thiết bị hiển thị `Online`, dữ liệu nhiệt ẩm cập nhật theo thời gian thực.
2. **Xử lý báo động tại chỗ:** Khi còi kêu do nhiệt độ ra ngoài dải +2.0°C đến +8.0°C, nhấn nút BTN2 (GPIO33 trên Classic / GPIO5 trên S3) để tắt chuông. Mạch mẫu dùng đèn LED thay còi: đèn sáng khi báo động và tắt khi nhấn BTN2.
3. **Cấu hình lại WiFi:** Nhấn giữ nút BOOT (GPIO0) trong 5 giây. Kết nối vào mạng `GSP-ESP32-XXXX`, truy cập `http://192.168.4.1` để nhập thông tin mạng mới.
4. **Đăng ký khóa thiết bị:** Làm một lần cho mỗi mạch, trước khi cấu hình WiFi. Xem [Dựng thiết bị thật, bước 5](../04_user_guides/hardware_setup.md#bước-5-đăng-ký-thiết-bị-với-máy-chủ).
5. **Lấy thẻ MicroSD để đối chiếu:** Ngắt nguồn mạch rồi rút thẻ. File `gsp_buffer.csv` chứa mọi bản ghi phát sinh khi mất mạng, kể cả bản ghi đã đồng bộ. Không sửa hoặc xóa `gsp_sync.txt`.
6. **Kiểm toán dữ liệu:** Nhấn nút "Kiểm toán chuỗi chữ ký GSP" trên Web Dashboard để đối soát tính toàn vẹn của chuỗi dữ liệu.
7. **Nhận cảnh báo Telegram:** Cấu hình một lần theo [hướng dẫn Telegram](../04_user_guides/telegram_setup.md). Khi đổi người trực, thêm hoặc xóa thành viên trong nhóm Telegram, không cần sửa hệ thống.
8. **Lập báo cáo thanh tra:** Chọn thiết bị và khoảng thời gian trên Web Dashboard, bấm "Lọc" rồi "Xuất CSV".

---

## 5. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| :--- | :--- | :--- |
| Web báo `Offline` | Mất nguồn hoặc ngắt kết nối WiFi quá 30 giây | Kiểm tra nguồn cấp và điểm phát sóng WiFi |
| Bản ghi có nhãn đỏ `TAMPERED` | Dữ liệu bị can thiệp trái phép trên đường truyền | Nhấn nút kiểm toán để xác định gói tin bị sửa đổi |
| Mọi bản ghi đều `TAMPERED`, kể cả khi không bị can thiệp | Chưa đăng ký public key, hoặc Simulator và mạch thật dùng chung `device_id` nhưng khác khóa | Xem log Backend, đăng ký lại khóa của nguồn dữ liệu đang dùng |
| OLED báo `SD: MISSING` | Thẻ lỏng, sai định dạng hoặc sai dây SPI | Kiểm tra thẻ FAT32 và dây nối; firmware tự thử gắn lại sau 1 giây rồi mỗi 5 giây, lý do lỗi in ra Serial (`[SD ERROR] Mount failed`) |
| Serial báo `[ECDSA ERROR]` | Khóa trong NVS bị hỏng hoặc NVS không ghi được | Chạy `pio run -t erase`, nạp lại firmware, cấu hình lại WiFi và đăng ký khóa mới bằng `--replace` |
| Không nhận được tin Telegram | Chưa cấu hình, sai token, bot bị xóa khỏi nhóm hoặc đang trong thời gian gộp tin | Chạy `docker compose exec backend python -m app.telegram_setup` và xem `docker compose logs backend` |
| Web báo `WS Reconnecting...` | Backend khởi động lại hoặc cổng 8000 bị chặn | Kiểm tra trạng thái container Backend qua lệnh `docker compose ps` |

---

## 6. Checklist an toàn thông tin

- [x] 1. Không lưu cứng mật khẩu WiFi trong Git; quản lý cấu hình qua NVS Flash.
- [x] 2. Kiến trúc dữ liệu một chiều: Thiết bị biên không mở cổng nhận lệnh điều khiển từ xa.
- [x] 3. Tính mã băm SHA-256 trên Canonical String tại thiết bị trước khi gửi.
- [x] 4. Ký số ECDSA secp256r1 thực tế; private key sinh trên chip, không có lệnh xuất ra ngoài.
- [ ] 4b. Bật Flash Encryption và Secure Boot để chống đọc private key qua cổng USB (ghi eFuse, không thể hoàn tác).
- [x] 5. Đánh số gói `seq_no` kết hợp timestamp `ts_rtc` chống Replay Attack.
- [x] 6. Khóa cứng thao tác UPDATE và DELETE trên bảng `telemetry_logs` bằng Trigger CSDL.
- [x] 7. Ghi nhật ký kiểm toán vào bảng `audit_logs`: giả mạo, vi phạm ngưỡng, kết nối và đăng ký khóa.
- [x] 8. Giới hạn CORS chỉ cho phép các phương thức đọc trên REST API.
- [x] 9. Giới hạn số lượng bản ghi tối đa mỗi truy vấn để chống DoS.
- [ ] 10. Bật xác thực người dùng trên Mosquitto Broker và kích hoạt TLS.
- [x] 10b. Token Telegram chỉ nằm trong `.env`, không ghi ra log hoặc Git.
- [ ] 11. Đổi mật khẩu mặc định trong `.env` trước khi bàn giao thực tế.
- [ ] 12. Thực hiện kiểm thử bàn giao chéo với nhóm khác.
