# Nhật ký vận hành 7 ngày và chỉ tiêu độ tin cậy

Kế hoạch thực hiện tại Tuần 13 (Sprint 5).

---

## 1. Nhật ký vận hành 7 ngày liên tục

| Ngày | Số bản tin Thành công / Thất bại | Sự cố mất kết nối (Thời điểm & Thời lượng) | Can thiệp thủ công | Hiện tượng bất thường |
| :--- | :--- | :--- | :--- | :--- |
| **Ngày 1** | `... / ...` | `[Ghi nhận ở ...]` | 0 lần | `[Ghi nhận ở ...]` |
| **Ngày 2** | `... / ...` | `[Ghi nhận ở ...]` | 0 lần | `[Ghi nhận ở ...]` |
| **Ngày 3** | `... / ...` | `[Ghi nhận ở ...]` | 0 lần | `[Ghi nhận ở ...]` |
| **Ngày 4** | `... / ...` | `[Ghi nhận ở ...]` | 0 lần | `[Ghi nhận ở ...]` |
| **Ngày 5** | `... / ...` | `[Ghi nhận ở ...]` | 0 lần | `[Ghi nhận ở ...]` |
| **Ngày 6** | `... / ...` | `[Ghi nhận ở ...]` | 0 lần | `[Ghi nhận ở ...]` |
| **Ngày 7** | `... / ...` | `[Ghi nhận ở ...]` | 0 lần | `[Ghi nhận ở ...]` |

---

## 2. Ba chỉ tiêu độ tin cậy

1. **Tỷ lệ nhận gói tin (Packet Delivery Ratio):**
   $$\text{PDR} = \frac{\text{Tổng bản ghi trong TimescaleDB}}{\text{Tổng bản tin thiết bị phát sinh (theo seq\_no)}} \times 100\% = \dots\% \quad (\text{Mục tiêu} \ge 99\%)$$
2. **Thời gian chạy liên tục không cần can thiệp (Max Continuous Uptime):** `... giờ` (Mục tiêu ≥ 168 giờ).
3. **Số lần can thiệp thủ công trong toàn đợt thử nghiệm:** `... lần` (Mục tiêu 0 lần).

---

## 3. Số liệu tạm từ hai ngày thử nghiệm

Đợt 7 ngày chưa chạy. Bảng dưới tính từ mạch thật ngày 24 và 25/12/2026, khi nhóm nhiều lần cố ý tắt máy và ngắt mạng, nên không thay cho kết quả 7 ngày.

| Chỉ tiêu | Giá trị |
| :--- | :--- |
| Tỷ lệ nhận gói tin | 98,0% (3102 / 3164) |
| Thời gian chạy liên tục dài nhất | Khoảng 3,6 giờ (23:36 đến 03:13) |
| Số lần can thiệp thủ công | Không ghi nhật ký nên không có số liệu |
