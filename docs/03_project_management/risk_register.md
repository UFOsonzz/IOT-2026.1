# Quản trị rủi ro

| Mã | Mô tả rủi ro | Khả năng | Ảnh hưởng | Phương án xử lý |
| :--- | :--- | :--- | :--- | :--- |
| **RR-01** | WiFi phòng lab lỗi hoặc chặn UDP Broadcast cổng 8888 | Cao | Cao | Hỗ trợ 3 tùy chọn mạng: WiFi chung, Hotspot máy tính và AP Direct 192.168.4.2 qua Captive Portal |
| **RR-02** | Cảm biến SHT30/SHT40 hoặc MicroSD hỏng, lỏng dây nối | Trung bình | Cao | Có linh kiện dự phòng; Firmware phát hiện lỗi I2C và ngừng gửi tin khi dữ liệu bất thường |
| **RR-03** | Lệch định dạng số thực hoặc timestamp giữa MCU và Server | Trung bình | Cao | Chuẩn hóa Canonical String định dạng `%.2f` và lấy timestamp UTC từ RTC DS3231 |
| **RR-04** | Sụt áp khi đóng Relay gây Brownout Reset vi điều khiển | Trung bình | Trung bình | Dùng nguồn 5V riêng cho cuộn hút Relay và còi, cách ly quang với chân điều khiển MCU |
| **RR-05** | Xung đột môi trường Docker giữa macOS và Windows | Thấp | Trung bình | Đồng bộ file `.env.example`, tách script khởi chạy riêng cho từng hệ điều hành |
| **RR-06** | Kẻ có mạch trong tay đọc private key từ Flash qua cổng USB | Thấp | Cao | Mỗi mạch một khóa riêng; đăng ký khóa mới khi nghi ngờ lộ; bật Flash Encryption và Secure Boot khi triển khai thật |
| **RR-07** | Chưa đăng ký public key trước khi gửi dữ liệu, bản ghi bị gắn `TAMPERED` vĩnh viễn do bảng bất biến | Trung bình | Trung bình | Đăng ký khóa trước khi cấu hình WiFi; log Backend phân biệt lỗi thiếu khóa với lỗi giả mạo |
| **RR-08** | Bản tin giả gửi trước với đúng `ts_rtc` chiếm khóa chính `(device_id, ts_rtc)`, bản ghi thật bị bỏ qua như bản trùng | Trung bình | Cao | Chặn kết nối ẩn danh tới Broker (PBI-16); nhóm xem xét đưa `sig_verified` vào khóa chính, cần migration CSDL |
| **RR-09** | Bản tin `alert` giả gửi vào Broker ẩn danh làm Telegram báo động sai, hoặc chiếm lượt gửi để cảnh báo thật chỉ được tính vào số tin đã gộp | Trung bình | Trung bình | Chỉ nhận thiết bị có trong bảng `devices`, gộp tin lặp theo cooldown, không chuyển tiếp nội dung chữ từ bản tin; xử lý triệt để bằng PBI-16 |
| **RR-10** | Lộ `TELEGRAM_BOT_TOKEN`, người khác gửi tin dưới danh nghĩa bot | Thấp | Cao | Token chỉ nằm trong `.env` (đã bị Git bỏ qua) và không ghi ra log; thu hồi bằng lệnh `/revoke` của @BotFather |
| **RR-11** | CSDL ngừng trong khi Broker và Backend vẫn chạy: Backend ghi log lỗi rồi bỏ bản ghi, thiết bị đã nhận PUBACK nên không lưu vào thẻ | Thấp | Cao | Chưa xử lý; hướng sửa là chỉ xác nhận với Broker sau khi đã ghi được vào CSDL |
| **RR-12** | Mất bản ghi trong hàng đợi RAM khi mạng và thẻ nhớ cùng không dùng được rồi thiết bị mất điện | Thấp | Cao | Đã gặp khi nhóm rút điện lúc đang phát triển (61 bản ghi). Web báo đúng khoảng `seq_no` bị thiếu; không rút điện khi OLED báo `SD: MISSING` lúc mất mạng |
