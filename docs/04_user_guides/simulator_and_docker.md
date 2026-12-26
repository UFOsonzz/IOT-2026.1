# Mô phỏng nâng cao và lệnh Docker

Cách chạy cơ bản nằm trong [README](../../README.md#chạy-thử-trên-máy-của-bạn).

## Mô phỏng bằng dòng lệnh

Dùng khi máy không mở được cửa sổ mô phỏng. Chạy tại thư mục gốc của dự án, sau `docker compose up -d --build`.

Cài đặt một lần. macOS, Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install paho-mqtt cryptography
```

Windows:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install paho-mqtt cryptography
```

Đăng ký thiết bị với máy chủ, cũng chỉ một lần:

```bash
python tools/device_identity.py GSP-TRUCK-01 | docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01
```

Mở menu mô phỏng:

```bash
python tools/dummy_simulator.py
```

| Phím | Tình huống |
| :---: | :--- |
| 1 | Số liệu bình thường |
| 2 | Nhiệt độ vượt ngưỡng |
| 3 | Gửi bù số liệu trong thẻ nhớ, có một bản ghi trùng để thử lọc trùng |
| 4 | Sửa nhiệt độ trên đường truyền |
| 5, 6 | Mất kết nối, kết nối lại |
| 7 | Chạy lần lượt các tình huống |
| 8 | Sửa nhiệt độ và tính lại mã băm, chỉ chữ ký mới phát hiện được |

Muốn chạy tự động từ đầu, dùng `python tools/dummy_simulator.py --mode auto --interval 3.0`.

## Thử sửa số liệu trong thẻ nhớ

Trong cửa sổ mô phỏng:

1. Tắt **Kết nối Wi-Fi** và chờ vài bản ghi được lưu vào thẻ.
2. Bấm **Rút thẻ nhớ ra để sửa trộm**.
3. Nhập số thứ tự bản ghi và nhiệt độ giả, bấm **Ghi đè vào thẻ SD**.
4. Cắm lại thẻ và bật Wi-Fi.

Bản ghi bị sửa lên web với nhãn `TAMPERED`, các bản ghi còn lại vẫn `Verified`.

## Chuyển giữa mô phỏng và mạch thật

Cả hai dùng chung tên `GSP-TRUCK-01`, và mỗi tên chỉ đăng ký được một khóa. Khi đổi từ bên này sang bên kia, đăng ký lại khóa với `--replace`. Tắt bên cũ trước, vì số liệu nó gửi sau đó sẽ bị gắn nhãn `TAMPERED`.

Chuyển sang mô phỏng (bật `.venv` trước):

```bash
python tools/device_identity.py GSP-TRUCK-01 | docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01 --replace
```

Chuyển sang mạch thật trên macOS, Linux:

```bash
docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01 --replace < device_public.pem
```

Chuyển sang mạch thật trên Windows PowerShell:

```powershell
Get-Content device_public.pem | docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01 --replace
```

## Lệnh Docker hay dùng

| Việc cần làm | Lệnh |
| :--- | :--- |
| Xem trạng thái | `docker compose ps` |
| Xem log của máy chủ | `docker compose logs -f backend` |
| Áp dụng thay đổi trong `.env` | `docker compose up -d` |
| Khởi động lại máy chủ | `docker compose restart backend` |
| Tắt, giữ số liệu | `docker compose down` |
| Tắt và **xóa hết** số liệu, kể cả khóa đã đăng ký | `docker compose down -v` |

`restart` không đọc lại `.env`. Nếu đổi `POSTGRES_USER`, `POSTGRES_PASSWORD` hoặc `POSTGRES_DB`, phải sửa cả `DATABASE_URL` cho khớp. Ba giá trị này chỉ có tác dụng khi cơ sở dữ liệu được tạo lần đầu.

## Các cổng đang dùng

| Cổng | Dùng cho |
| :--- | :--- |
| 5173 | Web dashboard |
| 8000 | API của máy chủ, tài liệu tại <http://localhost:8000/docs> |
| 1883 | Nhận số liệu từ thiết bị (MQTT) |
| 5432 | Cơ sở dữ liệu |
| 8888 (UDP) | Giúp ESP32 tự tìm địa chỉ máy tính |
