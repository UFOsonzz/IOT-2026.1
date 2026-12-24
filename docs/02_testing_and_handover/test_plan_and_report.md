# Kế hoạch và kết quả kiểm thử hệ thống

Ghi nhận kết quả kiểm thử theo các cấp độ và kịch bản bất lợi.

---

## 1. Kết quả kiểm thử 3 cấp độ

| Cấp độ | Thành phần kiểm thử | Phương pháp | Tiêu chí đạt | Kết quả Sprint 1 |
| :--- | :--- | :--- | :--- | :--- |
| **Unit Test** | Giải mã cảm biến SHT30 và SHT40 | Kiểm tra CRC-8, chuyển đổi dữ liệu thô sang nhiệt ẩm | Đúng công thức Datasheet, loại bỏ frame lỗi CRC | **Pass** |
| **Unit Test** | Giải mã thời gian thực DS3231 | Kiểm tra định dạng BCD, tính toán epoch UTC, năm nhuận | Mốc thời gian chính xác, lọc dữ liệu sai | **Pass** |
| **Unit Test** | Lọc rung phím Debounce | Bắt cạnh tín hiệu, lọc nhiễu 35ms, chống lặp khi giữ phím | Nhận diện đúng sự kiện nhấn đơn | **Pass** |
| **Unit Test** | Khóa dữ liệu bất biến TimescaleDB | Thao tác UPDATE và DELETE trên bảng `telemetry_logs` | CSDL từ chối, trả về lỗi SQLSTATE 42501 | **Pass** |
| **Integration Test** | Điểm cuối REST API | Chạy kiểm thử tự động `06_postman_collection.json` | 100% request trả về mã 200 OK | **Pass** |
| **System Test** | Mạch phần cứng đến Web Dashboard | Mạch thật ESP32 / ESP32-S3 gửi dữ liệu qua MQTT lên Web | Hiển thị thời gian thực, còi hú kích hoạt khi vượt ngưỡng | **Pass** |

### Kết quả Sprint 2 (2026-12-24)

| Cấp độ | Thành phần kiểm thử | Phương pháp | Kết quả |
| :--- | :--- | :--- | :--- |
| **Unit Test** | Codec CSV, ghi thẻ, offset đồng bộ, `seq_no` | `firmware/test/host/run_tests.sh`: mất điện giữa lúc ghi, rút thẻ, dòng hỏng, khởi động lại | **Pass** |
| **Unit Test** | Ký ECDSA trên firmware | Biên dịch `crypto_signer.cpp` với mbedTLS 3.6 thật, xác minh chữ ký, kiểm tra khóa hỏng | **Pass** |
| **Unit Test** | Xác thực ECDSA trên Backend | `pytest`: gói tin do mã firmware ký, chữ ký giả, chữ ký dummy, sai khóa | **Pass** |
| **Integration Test** | SQL đăng ký khóa, khử trùng cảnh báo và telemetry | `pytest` trên TimescaleDB thật (`RUN_DB_TESTS=1`) | **Pass** |
| **Integration Test** | Mã firmware với Mosquitto, Backend, TimescaleDB thật | Chạy mã uplink trên máy tính, 400 bản ghi, treo broker 5 giây rồi tắt broker 4 giây | **Pass**: 400/400 bản ghi, 0 trùng, 400 chữ ký hợp lệ |
| **System Test** | Ghi thẻ MicroSD, tự đồng bộ, `seq_no` sau mất điện và ký ECDSA trên mạch thật | Chạy trên ESP32 Classic và ESP32-S3 | **Pass** |

Lệnh chạy lại:

```bash
./firmware/test/host/run_tests.sh          # test_crypto cần mbedTLS 3.x, nếu thiếu sẽ báo SKIP
docker compose exec -e RUN_DB_TESTS=1 backend \
    sh -c "pip install -q -r requirements-dev.txt && python -m pytest"
```

### Kết quả Sprint 3 (2026-12-24)

| Cấp độ | Thành phần kiểm thử | Phương pháp | Kết quả |
| :--- | :--- | :--- | :--- |
| **Unit Test** | Gộp tin, thử lại, hàng đợi và cấu hình Telegram | `pytest`: HTTP 429, 401, 5xx, mất mạng; kiểm tra token không lọt vào thông báo lỗi | **Pass** |
| **Unit Test** | Tham số `from`, `to`, `cursor` và file CSV | `pytest`: múi giờ, giá trị sai, chuỗi giả dạng công thức Excel, dựng lại Canonical String | **Pass** |
| **Unit Test** | Thang đo biểu đồ, ngắt đường khi mất dữ liệu, gộp bản ghi | `vitest` | **Pass** |
| **Integration Test** | SQL của `audit_logs`, lọc thời gian và phân trang | `pytest` trên TimescaleDB thật (`RUN_DB_TESTS=1`) | **Pass** |
| **System Test** | Simulator → Mosquitto → Backend → Telegram giả lập | Cảnh báo trực tiếp, gói giả mạo, 40 vi phạm đẩy bù, `alert_code` giả, đổi trạng thái kết nối; máy chủ giả lập trả 429 ở lần gọi đầu | **Pass**: mỗi loại một tin, 40 vi phạm gộp thành một tin tóm tắt, tin trực tiếp tới sau khoảng 0,5 giây |
| **System Test** | Web Dashboard | Chrome: phân trang, lọc, xuất CSV, màn hình 390px | **Pass** |
| **System Test** | Tin nhắn tới điện thoại qua bot thật, độ trễ NFR-01 | Nhấn BTN3 trên mạch thật và bấm giờ | Chưa thực hiện, cần bot của nhóm |

```bash
docker compose run --rm --no-deps web npm test
```

> Test tích hợp tạo thiết bị `TEST-...` trong CSDL. Chỉ chạy trên CSDL phát triển.

---

## 2. Kiểm thử 4 kịch bản bất lợi

| Mã | Kịch bản | Quy trình kiểm thử | Kết quả mong đợi | Trạng thái |
| :--- | :--- | :--- | :--- | :--- |
| **ADV-01** | Mất kết nối mạng | Ngắt WiFi khi mạch đang đo | Lưu đệm offline, tự động đẩy bù khi có mạng | Đã kiểm chứng trên mạch thật (ESP32 Classic và ESP32-S3) |
| **ADV-02** | Khởi động lại máy chủ | Khởi động lại container Backend và TimescaleDB | Không mất gói tin nhờ cơ chế QoS 1 của MQTT | Đã cấu hình và kiểm chứng |
| **ADV-03** | Dữ liệu bị can thiệp | Sửa giá trị nhiệt độ gói tin trên đường truyền | Backend phát hiện lệch SHA-256, hoặc sai chữ ký ECDSA khi mã băm bị tính lại, gắn cờ `TAMPERED` | Đã kiểm chứng thành công |
| **ADV-04** | Tải đột biến | Gửi liên tiếp lượng lớn bản tin đồng bộ bù | TimescaleDB tự động khử trùng lặp qua khóa chính kép | Đã kiểm chứng thành công |
