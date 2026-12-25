# Bản tự đánh giá theo rubric môn học

Phụ trách: TV4 | Ngày chấm: 2026-12-25 | Phiên bản: commit `262697d`

Chấm theo rubric 100 điểm tại mục 5.4.1, slide chương 5 học phần IT4735. Bốn tiêu chí đầu và tiêu chí làm việc nhóm chấm theo hiện trạng. Riêng báo cáo và trình bày là điểm tạm tính, vì báo cáo, slide và video được lên lịch ở Sprint 6.

---

## 1. Kết quả

| Tiêu chí | Tối đa | Tự chấm | Tỷ lệ | Mức |
| :--- | :---: | :---: | :---: | :--- |
| Xác định bài toán | 10 | 8 | 80% | Đạt yêu cầu |
| Phân tích và thiết kế | 25 | 21 | 84% | Đạt yêu cầu |
| Xây dựng hệ thống | 35 | 28 | 80% | Đạt yêu cầu |
| Kiểm thử | 10 | 8 | 80% | Đạt yêu cầu |
| Báo cáo và trình bày (tạm tính) | 15 | 11 | 73% | Đạt yêu cầu |
| Làm việc nhóm | 5 | 4 | 80% | Đạt yêu cầu |
| **Tổng** | **100** | **80** | | |

Thang mức: Xuất sắc 85–100%, Đạt yêu cầu 65–84%, Cần cải thiện 50–64%, Chưa đạt dưới 50%.

---

## 2. Căn cứ chấm điểm

### Xác định bài toán: 8/10

- **Đã có:** Ba nhóm người dùng, 5 yêu cầu chức năng, 4 yêu cầu phi chức năng đều có con số và cách đo. Lợi ích được lượng hóa với hai kịch bản, trong đó kịch bản thận trọng cho kết quả không khả thi ([01_requirements_and_econ.md](../01_technical_dossier/01_requirements_and_econ.md)).
- **Còn thiếu:** Chưa có khảo sát người dùng thật. Số liệu kinh tế chưa ghi nguồn.

### Phân tích và thiết kế: 21/25

- **Đã có:** Sơ đồ 4 lớp có công nghệ từng chặng, bảng chân cho hai loại mạch, lược đồ CSDL có chỉ mục. Bốn quyết định về giao thức, luồng dữ liệu và CSDL có phương án loại bỏ kèm lý do ([03_system_architecture.md](../01_technical_dossier/03_system_architecture.md)).
- **Còn thiếu:** Vi điều khiển và cảm biến chưa có phương án so sánh. Sơ đồ ghi MQTTS trong khi hệ thống đang chạy MQTT không mã hóa.

### Xây dựng hệ thống: 28/35

- **Đã có:** Chạy thông từ cảm biến tới Web và Telegram trên mạch thật. Có đệm MicroSD và đẩy bù, ký và xác thực ECDSA, bảng dữ liệu cấm sửa xóa. Phần máy chủ dựng bằng một lệnh `docker compose up -d --build`.
- **Còn thiếu:** Broker cho kết nối ẩn danh và kênh truyền chưa mã hóa. REST API chưa có xác thực. Chưa vận hành thử 7 ngày. Rubric yêu cầu bảo mật kênh truyền và đợt chạy 7 ngày cho mức Xuất sắc.

### Kiểm thử: 8/10

- **Đã có:** Kiểm thử 3 mức, phần lớn chạy tự động: 118 test Backend (độ phủ 88%), 10 test Web, 8 chương trình test firmware và 6 kiểm tra API. Đã thử 4 kịch bản bất lợi ([test_plan_and_report.md](test_plan_and_report.md)).
- **Còn thiếu:** Nhật ký vận hành thử còn trống. Chưa thử bản tin không phải JSON và nhiều thiết bị gửi cùng lúc. NFR-03, NFR-04 chưa đo. Một đợt mất mạng thiếu 29 bản ghi, chưa rõ nguyên nhân.

### Báo cáo và trình bày: 11/15 (tạm tính)

- **Đã có:** Bảy trong tám thành phần hồ sơ kỹ thuật, gồm bảng chân kết nối và nhật ký 16 lỗi kèm bài học. Có kịch bản demo 8 bước.
- **Còn thiếu:** Thành phần thứ bảy mới có kịch bản demo, chưa có ảnh chụp giao diện. Báo cáo, slide và video dự phòng làm ở Sprint 6 (PBI-23, PBI-24). Điểm này giả định các phần đó hoàn thành đúng kế hoạch và sẽ chấm lại khi xong.

### Làm việc nhóm: 4/5

- **Đã có:** Phân công rõ theo lớp kiến trúc, mỗi PBI có người phụ trách ([product_backlog.md](../03_project_management/product_backlog.md)). Cả bốn thành viên cùng làm; trưởng nhóm tích hợp và commit thay các thành viên.
- **Còn thiếu:** Do cách commit trên, 41 trong 42 commit (không tính merge) đứng tên trưởng nhóm, nên lịch sử Git chưa thể hiện đóng góp từng người. Chưa có nhật ký công việc và đánh giá chéo, mới có một biên bản họp.

---

## 3. Việc cần làm để tăng điểm

Xếp theo mức ảnh hưởng tới điểm.

| Việc | Tiêu chí | PBI | Phụ trách |
| :--- | :--- | :--- | :--- |
| Bật mật khẩu và TLS cho Mosquitto, cập nhật firmware và Backend | Xây dựng, Thiết kế | PBI-16 (hiện chỉ có mật khẩu, cần bổ sung TLS) | TV2, TV4 |
| Chạy liên tục 7 ngày, ghi nhật ký và ba chỉ tiêu tin cậy | Xây dựng, Kiểm thử | PBI-20, PBI-21 | Cả nhóm |
| Viết báo cáo, làm slide, chụp giao diện, quay video demo | Báo cáo | PBI-23, PBI-24 | TV4, TV3 |
| Lập nhật ký công việc từng thành viên, phiếu đánh giá chéo (mẫu 5.7.4) và biên bản họp; từ nay ghi tên người làm trong commit (`Co-authored-by`) | Làm việc nhóm | Chưa có | Cả nhóm |
| Tìm nguyên nhân thiếu 29 bản ghi, thử bản tin sai định dạng và nhiều thiết bị | Kiểm thử | Chưa có | TV1, TV4 |
| Thêm bảng so sánh vi điều khiển và cảm biến | Thiết kế | Chưa có | TV1 |
| Phỏng vấn ít nhất một người dùng, ghi nguồn số liệu kinh tế | Bài toán | Chưa có | TV4 |
