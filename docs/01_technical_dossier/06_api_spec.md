# Giao diện API và hợp đồng dữ liệu

Phụ trách: TV2

---

## 1. Giao thức MQTT

| Topic | QoS | Retain | Chiều | Mục đích |
| :--- | :--- | :--- | :--- | :--- |
| `gsp/v1/{device_id}/telemetry` | `1` | `False` | Thiết bị → Server | Gửi dữ liệu đo thời gian thực. |
| `gsp/v1/{device_id}/sync` | `1` | `False` | Thiết bị → Server | Đẩy bù dữ liệu offline từ thẻ MicroSD, tự khử trùng lặp tại CSDL. |
| `gsp/v1/{device_id}/alert` | `1` | `False` | Thiết bị → Server | Báo động tức thời khi vượt ngưỡng GSP, lưu bảng `alerts` và phát lên WebSocket/Telegram. Gói đẩy bù từ thẻ nhớ cũng gửi kèm bản tin này với `ts_rtc` gốc. |
| `gsp/v1/{device_id}/status` | `1` | `True` | Thiết bị/Broker → Server | Báo `{"state":"ONLINE","sensor":"OK"}` khi kết nối, gửi lại với `"sensor":"ERROR"` khi mất cảm biến, hoặc gửi LWT `{"state":"OFFLINE"}` khi mất mạng. |

Trường `sensor` chỉ đổi sang `ERROR` khi cảm biến lỗi liên tục 5 giây, và về `OK` khi đọc tốt liên tục 10 giây, để dây lỏng không tạo cảnh báo dồn dập. Bản tin không có trường này (LWT, firmware cũ, hoặc mạch vừa khởi động chưa biết tình trạng cảm biến) giữ nguyên trạng thái cảm biến đã biết. Kênh `status` không có chữ ký.

### Cấu trúc chuỗi chuẩn hóa (Canonical String)

Dùng để tính mã băm SHA-256 và chữ ký ECDSA:

```text
<device_id>|<seq_no>|<ts_rtc>|<temp_2dec>|<hum_2dec>|<alert_code>
Ví dụ: GSP-TRUCK-01|1042|1761526800|4.25|62.50|0
```

### Mã băm và chữ ký số

| Trường | Định dạng | Cách tính |
| :--- | :--- | :--- |
| `sha256_hash` | 64 ký tự hex chữ thường | SHA-256 của Canonical String (UTF-8). |
| `ecdsa_sig` | Hex chữ thường, tối đa 144 ký tự | Chữ ký ECDSA `secp256r1` trên mã băm SHA-256 của Canonical String, cấu trúc DER. Bằng `UNSIGNED` nếu thiết bị không ký được. |

Backend chỉ đặt `sig_verified = true` khi **cả hai** điều kiện đúng:

1. SHA-256 tính lại từ dữ liệu nhận được trùng `sha256_hash`.
2. Chữ ký hợp lệ với public key trong `devices.ecdsa_pub_key` của `device_id` ghi trong gói tin.

Các trường hợp còn lại vẫn được lưu với `sig_verified = false`. Log Backend ghi lý do: `HASH_MISMATCH`, `SIGNATURE_INVALID` hoặc thiết bị chưa đăng ký public key.

> `bat_v` không nằm trong Canonical String nên không được chữ ký bảo vệ.

### Đăng ký public key của thiết bị

REST API chỉ đọc, nên quản trị viên đăng ký khóa bằng dòng lệnh trên máy chủ:

```bash
docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01 < device_public.pem
```

Lệnh từ chối ghi đè khóa đang dùng nếu thiếu `--replace`. Mỗi lần đăng ký được ghi vào `audit_logs` (`DEVICE_KEY_REGISTERED`).

---

## 2. REST API và WebSocket

| Phương thức | Đường dẫn | Tham số | Mã phản hồi | Quyền | Mô tả |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/devices` | Không | `200`, `500` | Người dùng, QA | Lấy danh sách thiết bị kèm thông số đo mới nhất. |
| `GET` | `/api/v1/devices/{device_id}/telemetry` | `limit` (1..500), `cursor`, `from`, `to` | `200`, `400`, `422`, `500` | Người dùng, QA | Truy vấn lịch sử dữ liệu đo, mới nhất trước, phân trang theo con trỏ (`ts_rtc < cursor`). |
| `GET` | `/api/v1/devices/{device_id}/telemetry/export` | `from`, `to` | `200`, `400`, `500` | Người dùng, QA | Tải file CSV mọi bản ghi trong khoảng thời gian, cũ nhất trước. |
| `GET` | `/api/v1/devices/{device_id}/gaps` | `from`, `to` | `200`, `400`, `500` | Người dùng, QA | Các khoảng `seq_no` bị thiếu, mới nhất trước, tối đa 100 khoảng. |
| `GET` | `/api/v1/devices/{device_id}/verify-chain` | `device_id` (Path) | `200`, `500` | Quản trị, QA | Kiểm toán toàn bộ chuỗi chữ ký số của thiết bị, trả về số bản ghi hợp lệ, bị sửa đổi và bị thiếu. |
| `WS` | `/ws/realtime` | WebSocket connection | `101` | Dashboard | Đẩy trực tiếp sự kiện `telemetry`, `sync`, `alert`, `status` theo thời gian thực. |

### Lọc theo thời gian và phân trang

- `from`, `to` và `cursor` nhận chuỗi ISO-8601 hoặc Unix epoch (giây). Chuỗi không ghi múi giờ được hiểu là UTC. Dấu `+` của múi giờ phải mã hóa thành `%2B` trên URL.
- Khoảng lọc áp dụng trên `ts_rtc` và tính cả hai đầu mút. Bỏ trống một đầu nghĩa là không giới hạn đầu đó.
- `next_cursor` bằng `null` khi đã hết dữ liệu. Khi gọi trang sau phải giữ nguyên `from` và `to`.
- Mốc thời gian sai định dạng hoặc `from` sau `to` trả về `400`; `limit` ngoài khoảng 1..500 trả về `422`.

```bash
curl "http://localhost:8000/api/v1/devices/GSP-TRUCK-01/telemetry?from=2026-12-24T00:00:00Z&to=2026-12-24T12:00:00Z&limit=100"
```

### Phát hiện bản ghi bị thiếu

Thiết bị tăng `seq_no` đúng 1 đơn vị cho mỗi bản ghi và ký số này cùng số đo. Xóa một dòng trên thẻ nhớ để lại số bị nhảy, còn đánh số lại thì làm sai chữ ký.

- Chỉ bản ghi có `sig_verified = true` được dùng làm mốc hai đầu. Bản ghi `TAMPERED` nằm giữa không bị tính là thiếu.
- `is_settled = false` nghĩa là thẻ nhớ có thể còn đang đẩy bù; khoảng trống được kết luận là thiếu sau 30 giây không có thay đổi. `missing_records` chỉ gồm khoảng đã kết luận, phần đang chờ nằm ở `pending_records`.
- Khoảng trống tự biến mất khi bản ghi được đẩy bù sau đó.
- Số tăng nhanh hơn 1 đơn vị mỗi giây, hoặc giảm, hoặc nhảy qua một lần đăng ký public key, được coi là đổi nguồn dữ liệu (ví dụ từ Simulator sang mạch thật) và không báo thiếu.
- Nhảy số chưa chứng minh có người xóa: mất điện khi bản ghi còn trên RAM hoặc hàng đợi RAM đầy cũng gây ra khoảng trống.

`gsp_compliance_status` của `verify-chain`: `COMPROMISED` khi có bản ghi `TAMPERED`, `INCOMPLETE` khi chỉ thiếu bản ghi, `VERIFIED` khi không có cả hai.

### Định dạng file CSV

Mã hóa UTF-8 có BOM để mở trực tiếp bằng Excel. Các cột:

```text
device_id, seq_no, ts_rtc_utc, ts_epoch, received_at_utc, is_backfill, temp_c, hum_pct, bat_v, alert_code, sig_verified, sha256_hash, ecdsa_sig
```

Ghép `device_id|seq_no|ts_epoch|temp_c|hum_pct|alert_code` cho lại đúng Canonical String, nên thanh tra viên kiểm tra được chữ ký từ file mà không cần truy cập CSDL. Mã băm hoặc chữ ký giả bắt đầu bằng `=`, `+`, `-`, `@` được thêm dấu `'` ở đầu để Excel không chạy như công thức.

---

## 3. Cảnh báo Telegram

Backend gọi phương thức `sendMessage` của Telegram Bot API qua HTTPS.

| Sự kiện | Điều kiện | Tin nhắn |
| :--- | :--- | :--- |
| Vượt ngưỡng nhiệt | Bản tin `alert` mới, `ts_rtc` trong vòng 120 giây | `🚨 CẢNH BÁO NHIỆT ĐỘ GSP` |
| Vượt ngưỡng, dữ liệu gửi trễ | Bản tin `alert` mới, `ts_rtc` cũ hơn 120 giây | `🕘 VI PHẠM NHIỆT ĐỘ (DỮ LIỆU GỬI TRỄ)`, một tin tóm tắt cho cả đợt |
| Dữ liệu giả mạo | `HASH_MISMATCH` hoặc `SIGNATURE_INVALID` | `🛑 PHÁT HIỆN DỮ LIỆU GIẢ MẠO` |
| Mất hoặc có lại tín hiệu cảm biến | Trường `sensor` trong bản tin `status` thay đổi | `🔌 MẤT TÍN HIỆU CẢM BIẾN`, `✅ CẢM BIẾN HOẠT ĐỘNG TRỞ LẠI` |

- Vi phạm đẩy bù được gộp thành một tin (số lần, nhiệt độ thấp nhất và cao nhất, thời điểm đầu và cuối), gửi sau 15 giây không có dữ liệu mới.
- Bản tin `alert` có `alert_code` khác 1 và 2 bị từ chối.
- Tin về cảm biến: lần đầu gửi ngay, các tin sau của cùng thiết bị cách nhau ít nhất 30 giây và luôn báo trạng thái cuối cùng.
- Với cảnh báo vượt ngưỡng trực tiếp và dữ liệu giả mạo, mỗi thiết bị chỉ gửi một tin cho mỗi loại sự kiện trong `TELEGRAM_COOLDOWN_SECONDS` (mặc định 300 giây). Tin kế tiếp ghi số cảnh báo đã gộp.
- Lỗi mạng, HTTP 429 và 5xx được thử lại trong tối đa 1 giờ, khoảng chờ tăng dần đến 60 giây. Lỗi cấu hình (401, 403, 400) không thử lại.
- Trường `message` trong bản tin MQTT không được đưa vào Telegram vì kênh `alert` không có chữ ký; nội dung do Backend tự dựng từ số đo.
- Thiết bị chưa đăng ký public key không bị coi là giả mạo, chỉ ghi log Backend.
