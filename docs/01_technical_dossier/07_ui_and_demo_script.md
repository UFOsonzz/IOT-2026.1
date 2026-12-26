# Giao diện và kịch bản demo

Phụ trách: TV3

---

## 1. Các chế độ hiển thị trên Web Dashboard

1. **Bình thường:** Trạng thái `Online`, nhiệt độ và độ ẩm trong ngưỡng an toàn GSP (+2.0°C đến +8.0°C), chữ ký hợp lệ. Thang nhiệt cạnh số đo cho thấy nhiệt độ còn cách ngưỡng bao xa.
2. **Cảnh báo:** Số đo và vạch trên thang nhiệt chuyển đỏ khi nhiệt độ vượt ngưỡng an toàn, đầu trang hiện khung cảnh báo đỏ có biểu tượng nhấp nháy.
3. **Kiểm toán:** Gói tin bị can thiệp trên đường truyền sẽ bị gắn cờ `TAMPERED`, kết quả kiểm toán chuỗi chữ ký báo vi phạm toàn vẹn.

4. **Mất cảm biến:** Thiết bị vẫn `Online` nhưng có cảnh báo "Mất tín hiệu cảm biến", nhiệt độ và độ ẩm ghi "Số đo cũ".
5. **Thiếu bản ghi:** Cảnh báo ghi tổng số bản ghi thiếu, bấm "Xem các khoảng bị thiếu" để xem từng khoảng. Dòng xen trong bảng ghi rõ khoảng `seq_no` bị nhảy, ví dụ "Thiếu 5 bản ghi: #3120–#3124".
6. **Mất kết nối:** Trạng thái `Offline`, có cảnh báo kèm thời điểm mất kết nối. Số đo cuối ghi "Số đo cũ", không ghi "Đạt chuẩn GSP".

Mọi cảnh báo nằm trong một khối ở đầu trang, việc nặng nhất ở trên cùng.

### Bộ lọc, biểu đồ và báo cáo

- **Trực tiếp / Lịch sử:** Chế độ Trực tiếp cập nhật qua WebSocket. Chọn khoảng thời gian hoặc bấm "Cũ hơn" để chuyển sang Lịch sử; bảng và biểu đồ đứng yên, số đo hiện tại vẫn theo dữ liệu trực tiếp. Bấm "Tùy chọn" để tự nhập khoảng thời gian.
- **Biểu đồ:** Đồ thị nhiệt độ (tô nền dải an toàn), độ ẩm và điện áp pin dùng chung trục thời gian, vẽ đúng các bản ghi trong bảng (tối đa 500). Khoảng thời gian thực tế của trang đang xem ghi dưới tiêu đề "Nhật ký đo". Đồ thị pin chỉ hiện khi mạch đã nối phần đo pin. Đường bị ngắt tại khoảng mất dữ liệu; bản ghi `TAMPERED` hiện dấu ✕ và không nối vào đường.
- **Chi tiết bản ghi:** Bấm vào một dòng để xem mã băm SHA-256, chữ ký ECDSA, điện áp pin và thời điểm máy chủ nhận.
- **Xuất CSV:** Tải mọi bản ghi trong khoảng thời gian đang lọc, không chỉ trang đang xem.
- **Múi giờ:** Giao diện dùng giờ của trình duyệt; file CSV dùng giờ UTC.

---

## 2. Kịch bản demo

| Bước | Thao tác | Hiện tượng trên mạch và giao diện | Trạng thái |
| :--- | :--- | :--- | :--- |
| **Bước 1** | Bật Docker và cấp nguồn mạch ESP32 / ESP32-S3 | Thiết bị chuyển `Online`; dữ liệu nhiệt ẩm từ SHT30/SHT40 và timestamp từ DS3231 đẩy lên Web mỗi 10 giây. | Đã hoàn thành |
| **Bước 2** | Nhấn BTN3 (GPIO25 trên Classic / GPIO15 trên S3) hoặc làm nóng cảm biến | Nhiệt độ vượt 8.0°C, Relay kích hoạt còi và đèn tại chỗ, Web Dashboard hiện cảnh báo đỏ, điện thoại nhận tin Telegram. | Web và Telegram đã kiểm chứng trên mạch thật (cấu hình bot theo [hướng dẫn Telegram](../04_user_guides/telegram_setup.md)). Mạch trong ảnh chưa lắp relay và còi |
| **Bước 3** | Nhấn BTN2 (GPIO33 trên Classic / GPIO5 trên S3) | Còi ngắt âm thanh tại chỗ, sự cố cảnh báo vẫn lưu trên Web phục vụ truy xuất. | Đã có trong firmware; cần lắp relay và còi để trình diễn |
| **Bước 4** | Nhấn rồi thả ngay nút BOOT để ngắt WiFi của mạch (không giữ 5 giây: sẽ xóa cấu hình WiFi) | Sau khoảng 45 giây (1,5 lần keepalive) Broker phát LWT chuyển trạng thái sang `Offline` trên Web. Trang 2 của OLED hiển thị số byte chờ đồng bộ tăng dần. | Đã kiểm chứng trên mạch thật (nút BOOT: ESP32-S3) |
| **Bước 5** | Nhấn lại nút BOOT để nối WiFi | Dữ liệu trên thẻ MicroSD tự đẩy bù qua kênh sync, số byte chờ về 0, bảng dữ liệu không thiếu `seq_no`. | Đã kiểm chứng trên mạch thật (nút BOOT: ESP32-S3) |
| **Bước 6** | CLI Simulator, chọn `4`: sửa nhiệt độ trong gói tin | Backend phát hiện lệch SHA-256, gắn nhãn đỏ `TAMPERED`, ghi `TAMPER_DETECTED` vào `audit_logs` và báo Telegram. | Đã hoàn thành |
| **Bước 7** | CLI Simulator, chọn `8`: sửa nhiệt độ và tính lại SHA-256 | Mã băm khớp nhưng chữ ký ECDSA sai, bản ghi vẫn bị gắn nhãn `TAMPERED`. | Đã hoàn thành |
| **Bước 8** | Chọn khoảng "24 giờ", rê chuột trên biểu đồ rồi bấm "Xuất CSV" | Các biểu đồ cùng hiện số đo tại một thời điểm; file CSV tải về mở được bằng Excel. | Đã hoàn thành |
| **Bước 9** | Rút dây SDA của cảm biến khi mạch đang chạy, hoặc CLI Simulator chọn `9` | Sau khoảng 5 giây, Web hiện "Mất tín hiệu cảm biến" và Telegram báo tin. Cắm lại (Simulator chọn `10`): sau khoảng 10 giây Web trở lại bình thường. | Đã thử bằng Simulator, chưa thử trên mạch thật |
| **Bước 10** | Ngắt WiFi vài phút, rút thẻ, dùng VS Code xóa vài dòng chưa đồng bộ trong `gsp_buffer.csv`, cắm lại thẻ rồi nối WiFi. Hoặc CLI Simulator chọn `11` | Sau khoảng 30 đến 40 giây, Web báo thiếu đúng khoảng đã xóa. Nút kiểm toán báo `INCOMPLETE`, hoặc `COMPROMISED` nếu trước đó đã có bản ghi `TAMPERED`. | Đã kiểm chứng trên mạch thật với một bản ghi bị xóa (4021) |

---

## 3. Video demo

Video dài 12 phút 44 giây, quay trên mạch thật tối 25/12/2026: [thư mục Google Drive](https://drive.google.com/drive/folders/10hPGyCS2yaN1mbGYFDPPzhpIhZmluPCI). Dùng khi không demo trực tiếp được.

| Thời điểm | Nội dung |
| :--- | :--- |
| 0:00 | Giới thiệu mạch, Web, số đo trực tiếp và chữ ký của một bản ghi |
| 2:10 | Nhấn BOOT ngắt WiFi, số byte chờ gửi trên OLED tăng dần |
| 4:30 | Rút thẻ, sửa nhiệt độ bản ghi 3996 thành 7,90 |
| 6:00 | Cắm thẻ, nối lại mạng: Web nhận dữ liệu đẩy bù và gắn `TAMPERED` cho đúng bản ghi 3996 |
| 8:20 | Lặp lại, lần này xóa dòng của bản ghi 4021: Web báo thiếu đúng số đó |
| 11:20 | Vặn nhiệt độ lên 9,5°C: Web báo đỏ, điện thoại nhận tin Telegram |
