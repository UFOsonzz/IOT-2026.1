# Giao diện và kịch bản demo

Phụ trách: TV3

---

## 1. Các chế độ hiển thị trên Web Dashboard

1. **Bình thường:** Trạng thái `ONLINE`, nhiệt độ và độ ẩm trong ngưỡng an toàn GSP (+2.0°C đến +8.0°C), chữ ký hợp lệ.
2. **Cảnh báo:** Thẻ đo nhấp nháy đỏ khi nhiệt độ vượt ngưỡng an toàn.
3. **Kiểm toán:** Gói tin bị can thiệp trên đường truyền sẽ bị gắn cờ `TAMPERED`, kết quả kiểm toán chuỗi chữ ký báo vi phạm toàn vẹn.

4. **Mất cảm biến:** Thiết bị vẫn `ONLINE` nhưng có banner `MẤT TÍN HIỆU CẢM BIẾN`, thẻ nhiệt độ và độ ẩm ghi `SỐ ĐO CŨ`.
5. **Thiếu bản ghi:** Banner và dòng xen trong bảng ghi rõ khoảng `seq_no` bị nhảy, ví dụ "Thiếu #3120–#3124".

### Bộ lọc, biểu đồ và báo cáo

- **Trực tiếp / Lịch sử:** Chế độ Trực tiếp cập nhật qua WebSocket. Chọn khoảng thời gian hoặc bấm "Cũ hơn" để chuyển sang Lịch sử; bảng và biểu đồ đứng yên, 4 thẻ chỉ số vẫn theo dữ liệu trực tiếp.
- **Biểu đồ:** Ba đồ thị nhiệt độ, độ ẩm và điện áp pin dùng chung trục thời gian, vẽ đúng các bản ghi trong bảng (tối đa 500). Đường bị ngắt tại khoảng mất dữ liệu; bản ghi `TAMPERED` hiện dấu ✕ và không nối vào đường.
- **Xuất CSV:** Tải mọi bản ghi trong khoảng thời gian đang lọc, không chỉ trang đang xem.
- **Múi giờ:** Giao diện dùng giờ của trình duyệt; file CSV dùng giờ UTC.

---

## 2. Kịch bản demo

| Bước | Thao tác | Hiện tượng trên mạch và giao diện | Trạng thái |
| :--- | :--- | :--- | :--- |
| **Bước 1** | Bật Docker và cấp nguồn mạch ESP32 / ESP32-S3 | Thiết bị chuyển `ONLINE`; dữ liệu nhiệt ẩm từ SHT30/SHT40 và timestamp từ DS3231 đẩy lên Web mỗi 10 giây. | Đã hoàn thành |
| **Bước 2** | Nhấn BTN3 (GPIO25 trên Classic / GPIO15 trên S3) hoặc làm nóng cảm biến | Nhiệt độ vượt 8.0°C, Relay kích hoạt còi và đèn tại chỗ, Web Dashboard nhấp nháy cảnh báo đỏ, điện thoại nhận tin Telegram. | Đã hoàn thành (cấu hình bot theo [hướng dẫn Telegram](../04_user_guides/telegram_setup.md)) |
| **Bước 3** | Nhấn BTN2 (GPIO33 trên Classic / GPIO5 trên S3) | Còi ngắt âm thanh tại chỗ, sự cố cảnh báo vẫn lưu trên Web phục vụ truy xuất. | Đã hoàn thành |
| **Bước 4** | Nhấn rồi thả ngay nút BOOT để ngắt WiFi của mạch (không giữ 5 giây: sẽ xóa cấu hình WiFi) | Sau khoảng 45 giây (1,5 lần keepalive) Broker phát LWT chuyển trạng thái sang `OFFLINE` trên Web. Trang 2 của OLED hiển thị số byte chờ đồng bộ tăng dần. | Đã kiểm chứng trên mạch thật (nút BOOT: ESP32-S3) |
| **Bước 5** | Nhấn lại nút BOOT để nối WiFi | Dữ liệu trên thẻ MicroSD tự đẩy bù qua kênh sync, số byte chờ về 0, bảng dữ liệu không thiếu `seq_no`. | Đã kiểm chứng trên mạch thật (nút BOOT: ESP32-S3) |
| **Bước 6** | CLI Simulator, chọn `4`: sửa nhiệt độ trong gói tin | Backend phát hiện lệch SHA-256, gắn nhãn đỏ `TAMPERED`, ghi `TAMPER_DETECTED` vào `audit_logs` và báo Telegram. | Đã hoàn thành |
| **Bước 7** | CLI Simulator, chọn `8`: sửa nhiệt độ và tính lại SHA-256 | Mã băm khớp nhưng chữ ký ECDSA sai, bản ghi vẫn bị gắn nhãn `TAMPERED`. | Đã hoàn thành |
| **Bước 8** | Chọn khoảng "24 giờ", rê chuột trên biểu đồ rồi bấm "Xuất CSV" | Ba biểu đồ cùng hiện số đo tại một thời điểm; file CSV tải về mở được bằng Excel. | Đã hoàn thành |
| **Bước 9** | Rút dây SDA của cảm biến khi mạch đang chạy, hoặc CLI Simulator chọn `9` | Sau khoảng 5 giây, Web hiện `MẤT TÍN HIỆU CẢM BIẾN` và Telegram báo tin. Cắm lại (Simulator chọn `10`): sau khoảng 10 giây Web trở lại bình thường. | Đã thử bằng Simulator, chưa thử trên mạch thật |
| **Bước 10** | Ngắt WiFi vài phút, rút thẻ, dùng VS Code xóa vài dòng chưa đồng bộ trong `gsp_buffer.csv`, cắm lại thẻ rồi nối WiFi. Hoặc CLI Simulator chọn `11` | Sau khoảng 30 đến 40 giây, Web báo "Thiếu #…" đúng khoảng đã xóa. Nút kiểm toán báo `INCOMPLETE`, hoặc `COMPROMISED` nếu trước đó đã có bản ghi `TAMPERED`. | Đã thử bằng Simulator, chưa thử trên mạch thật |
