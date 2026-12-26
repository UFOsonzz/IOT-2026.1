# Kế hoạch và kết quả kiểm thử hệ thống

Ghi nhận kết quả kiểm thử theo các cấp độ và kịch bản bất lợi.

> **Nguồn nhiệt độ khi thử trên mạch:** Để chủ động tạo mức an toàn, quá nóng và quá lạnh, nhóm dùng Arduino Nano giả lập cảm biến SHT40 qua I2C ([mã nguồn và cách nối](../../tools/sht40_emulator/README.md)). ESP32, đường I2C, thẻ nhớ, chữ ký và đường truyền là thật; giá trị nhiệt độ, độ ẩm là giả lập. Thiết bị cũng đã chạy với SHT40 thật: nhóm trình diễn trên lớp, hà hơi vào cảm biến để nhiệt độ và độ ẩm tăng. Lần thử này không so với nhiệt kế chuẩn. Vì vậy các kết quả dưới đây không chứng minh sai số đo của cảm biến (NFR-03).

---

## 1. Kết quả kiểm thử 3 cấp độ

| Cấp độ | Thành phần kiểm thử | Phương pháp | Tiêu chí đạt | Kết quả Sprint 1 |
| :--- | :--- | :--- | :--- | :--- |
| **Unit Test** | Giải mã cảm biến SHT30 và SHT40 | Kiểm tra CRC-8, chuyển đổi dữ liệu thô sang nhiệt ẩm | Đúng công thức Datasheet, loại bỏ frame lỗi CRC | **Pass** |
| **Unit Test** | Giải mã thời gian thực DS3231 | Kiểm tra định dạng BCD, tính toán epoch UTC, năm nhuận | Mốc thời gian chính xác, lọc dữ liệu sai | **Pass** |
| **Unit Test** | Lọc rung phím Debounce | Bắt cạnh tín hiệu, lọc nhiễu 35ms, chống lặp khi giữ phím | Nhận diện đúng sự kiện nhấn đơn | **Pass** |
| **Unit Test** | Khóa dữ liệu bất biến TimescaleDB | Thao tác UPDATE và DELETE trên bảng `telemetry_logs` | CSDL từ chối, trả về lỗi SQLSTATE 42501 | **Pass** |
| **Integration Test** | Điểm cuối REST API | Chạy kiểm thử tự động `06_postman_collection.json` | 100% request trả về mã 200 OK | **Pass** |
| **System Test** | Mạch phần cứng đến Web Dashboard | Mạch thật ESP32 / ESP32-S3 gửi dữ liệu qua MQTT lên Web | Hiển thị thời gian thực, báo động tại chỗ kích hoạt khi vượt ngưỡng (đèn LED mô phỏng relay và còi) | **Pass** |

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
| **System Test** | Tin nhắn tới điện thoại qua bot thật, độ trễ NFR-01 | Mạch thật gửi cảnh báo, bot thật gửi tin | **Pass** ở Sprint 4, xem bảng dưới |

```bash
docker compose run --rm --no-deps web npm test
```

> Test tích hợp tạo thiết bị `TEST-...` trong CSDL. Chỉ chạy trên CSDL phát triển.

### Kết quả Sprint 4 (2026-12-25, commit `262697d`)

| Cấp độ | Thành phần kiểm thử | Phương pháp | Kết quả |
| :--- | :--- | :--- | :--- |
| **Unit Test** | Firmware, gồm ký ECDSA | `run_tests.sh` trong container Debian có mbedTLS 3 | **Pass**: 8/8 chương trình test |
| **Unit Test** | Web | `vitest` | **Pass**: 10/10 |
| **Unit + Integration** | Backend | `pytest` với TimescaleDB tạm (`RUN_DB_TESTS=1`) | **Pass**: 118/118, độ phủ 88% |
| **Integration Test** | REST API | Chạy `06_postman_collection.json` bằng newman | **Pass**: 3 request, 6/6 kiểm tra |
| **System Test** | Mạch thật tới Web và Telegram | Nhóm chạy trên mạch thật | **Pass** |

Số đo từ CSDL và log Backend, phiên mạch thật từ 00:14 đến 08:52 ngày 2026-12-25 (giờ Việt Nam; mạch tắt khoảng 4 giờ 24 phút trong phiên):

| Chỉ số | Kết quả |
| :--- | :--- |
| Bản ghi nhận được / số `seq_no` đã cấp | 1409 / 1438 (98,0%) |
| Bản ghi đẩy bù từ thẻ nhớ | 161 |
| Độ trễ từ lúc đo tới CSDL, 1248 bản ghi trực tiếp | Trung vị 1,1 giây; 95% dưới 1,8 giây; lớn nhất 2,3 giây |
| Độ trễ cảnh báo tới Backend, 9 lần nhiệt độ dưới 2,0°C | 1,0 đến 2,1 giây |
| Độ trễ cảnh báo tới máy chủ Telegram, 1 lần | Khoảng 3 giây |

`ts_rtc` chỉ có độ phân giải 1 giây nên các độ trễ trên có sai số tới 1 giây.

**Bản ghi thiếu:** thiếu 29 bản ghi liên tiếp (`seq_no` 2225 đến 2253) trong đợt mất mạng 03:00 đến 03:09. Nguyên nhân: nhóm rút điện lúc đang code thử, khi bản ghi còn nằm trong RAM. Từ `seq_no` 2254 đến hết phiên không thiếu bản ghi nào.

### Kết quả Sprint 6 (2026-12-25, commit `d812bed`)

| Cấp độ | Thành phần kiểm thử | Phương pháp | Kết quả |
| :--- | :--- | :--- | :--- |
| **Unit Test** | Firmware | `run_tests.sh` trên máy tính | **Pass**: 8 chương trình test; `test_crypto` SKIP vì máy thiếu mbedTLS (đã Pass ở Sprint 4) |
| **Unit Test** | Web | `vitest` | **Pass**: 19/19 |
| **Unit + Integration** | Backend | `pytest` với TimescaleDB tạm (`RUN_DB_TESTS=1`) | **Pass**: 137/137, độ phủ 90% |
| **System Test** | Sửa và xóa bản ghi trên thẻ MicroSD | Mạch thật, có trong [video demo](https://drive.google.com/drive/folders/10hPGyCS2yaN1mbGYFDPPzhpIhZmluPCI) | **Pass**: bản ghi 3996 bị gắn `TAMPERED`, Web báo thiếu đúng bản ghi 4021 |

Số liệu mạch thật từ 23:36 ngày 24/12 đến 21:11 ngày 25/12/2026 (`seq_no` 1001 đến 4164), gồm cả phiên của Sprint 4:

| Chỉ số | Kết quả |
| :--- | :--- |
| Bản ghi nhận được / số `seq_no` đã cấp | 3102 / 3164 (98,0%) |
| Bản ghi đẩy bù từ thẻ nhớ | 458 |
| Bản ghi trùng | 0 |
| Độ trễ trung vị, 2644 bản ghi trực tiếp | 1 giây |
| Bản ghi trực tiếp tới trong vòng 2 giây | 98,9% |
| Đợt mất mạng dài nhất có đủ dữ liệu | Gần 15 phút, đẩy bù 90/90 bản ghi |

**Bản ghi thiếu:** 62 bản ghi, Web đều báo đúng khoảng bị thiếu. Một bản ghi (4021) do nhóm cố ý xóa khi quay demo. 61 bản ghi còn lại nằm trong hai đoạn 2225 đến 2253 (29 bản ghi) và 3472 đến 3503 (32 bản ghi). Hai đoạn này phát sinh lúc nhóm đang code thử: bản ghi còn nằm trong RAM, chưa kịp ghi thẻ thì mạch bị rút điện. Khi thử hệ thống đã hoàn thiện, nhóm không thấy bản ghi nào bị mất mà không có thông báo.

---

## 2. Kiểm thử 4 kịch bản bất lợi

| Mã | Kịch bản | Quy trình kiểm thử | Kết quả mong đợi | Trạng thái |
| :--- | :--- | :--- | :--- | :--- |
| **ADV-01** | Mất kết nối mạng | Ngắt WiFi khi mạch đang đo | Lưu đệm offline, tự động đẩy bù khi có mạng | Đã kiểm chứng trên mạch thật (ESP32 Classic và ESP32-S3) |
| **ADV-02** | Khởi động lại máy chủ | Khởi động lại container Backend và TimescaleDB | Không mất gói tin nhờ cơ chế QoS 1 của MQTT | Đã cấu hình và kiểm chứng |
| **ADV-03** | Dữ liệu bị can thiệp | Sửa giá trị nhiệt độ gói tin trên đường truyền | Backend phát hiện lệch SHA-256, hoặc sai chữ ký ECDSA khi mã băm bị tính lại, gắn cờ `TAMPERED` | Đã kiểm chứng thành công |
| **ADV-04** | Tải đột biến | Gửi liên tiếp lượng lớn bản tin đồng bộ bù | TimescaleDB tự động khử trùng lặp qua khóa chính kép | Đã kiểm chứng thành công |

So với yêu cầu của môn học (mục 5.2.8) còn hai phần chưa có bằng chứng: bản tin không phải JSON gửi vào Broker (mới có test với giá trị `NaN` và trường quá dài), và nhiều thiết bị gửi cùng lúc (mới thử một thiết bị đẩy bù 400 bản ghi).
