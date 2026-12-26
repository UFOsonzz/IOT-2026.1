# Cài đặt cảnh báo Telegram

Backend nhắn tin khi nhiệt độ vượt ngưỡng hoặc phát hiện dữ liệu giả mạo. Phần này không bắt buộc; hệ thống vẫn chạy bình thường khi để trống cấu hình.

## Bước 1: Tạo bot

1. Trong Telegram, tìm **@BotFather** (có dấu tích xanh) và bấm **Start**.
2. Gửi `/newbot`, nhập tên hiển thị (VD: `GSP Cold Chain`), rồi nhập username kết thúc bằng `bot` (VD: `gsp_coldchain_nhom1_bot`).
3. BotFather trả về token dạng `1234567890:AAH...`. Ai có token đều điều khiển được bot, nên không gửi token vào nhóm chat và không commit lên Git.

## Bước 2: Điền token

Mở file `.env` ở thư mục gốc và điền token (nếu file chưa có hai dòng này thì thêm vào):

```bash
TELEGRAM_BOT_TOKEN=1234567890:AAH...
TELEGRAM_CHAT_ID=
```

Nạp lại cấu hình:

```bash
docker compose up -d backend
```

> Dùng `up -d`, không dùng `restart`: lệnh `restart` không đọc lại `.env`.

## Bước 3: Lấy chat ID

Chọn nơi nhận tin:

- **Một người:** Mở bot vừa tạo và bấm **Start**.
- **Cả nhóm trực:** Tạo nhóm Telegram, thêm bot vào nhóm, rồi gửi `/start@<username_của_bot>` trong nhóm.

Chạy lệnh sau để xem chat ID:

```bash
docker compose exec backend python -m app.telegram_setup
```

Chép dòng `TELEGRAM_CHAT_ID=...` vào `.env`. ID của nhóm là số âm, giữ nguyên dấu `-`.

## Bước 4: Gửi tin thử

```bash
docker compose up -d backend
docker compose exec backend python -m app.telegram_setup
```

Điện thoại nhận được tin "✅ Hệ thống GSP Cold-Chain đã kết nối Telegram thành công." là đã cấu hình đúng. Sau đó thử cảnh báo thật: nhấn BTN3 trên mạch, hoặc chọn kịch bản `2` (quá nhiệt) và `4` (giả mạo) trong [bản mô phỏng dòng lệnh](simulator_and_docker.md#mô-phỏng-bằng-dòng-lệnh).

## Lệnh tra cứu

Gửi lệnh cho bot, hoặc gõ `/` để chọn từ menu. Các lệnh chỉ xem dữ liệu, không điều khiển thiết bị.

| Lệnh | Thông tin trả về |
| :--- | :--- |
| `/nhietdo` | Nhiệt độ, độ ẩm mới nhất, so với ngưỡng của thiết bị; cảnh báo nếu số liệu cũ hơn 2 phút |
| `/trangthai` | Online/Offline, tình trạng cảm biến, lần liên lạc cuối, điện áp pin, phiên bản firmware khai báo trong bảng `devices` |
| `/canhbao` | 5 cảnh báo nhiệt độ gần nhất |
| `/homnay` | Nhiệt độ thấp nhất, cao nhất, trung bình và số lần đo ngoài ngưỡng từ 0 giờ (giờ Việt Nam) |
| `/xacthuc` | Số bản ghi có chữ ký hợp lệ, không hợp lệ, số bản ghi bị thiếu và lần nghi giả mạo gần nhất |
| `/help` | Danh sách lệnh |

Bot chỉ trả lời cuộc trò chuyện `TELEGRAM_CHAT_ID`; nếu đó là nhóm, mọi thành viên đều tra cứu được. Lệnh gửi lúc Backend ngừng quá 5 phút sẽ bị bỏ qua. Mỗi bot chỉ chạy được với một Backend tại một thời điểm.

## Tần suất gửi

Thiết bị báo động lặp lại mỗi 10 giây trong suốt thời gian vượt ngưỡng. Để không làm phiền người trực, mỗi loại sự cố của một thiết bị chỉ gửi một tin trong 300 giây; tin sau ghi số cảnh báo đã gộp. Khi demo, giảm khoảng này trong `.env` (`TELEGRAM_COOLDOWN_SECONDS=30`) rồi chạy lại `docker compose up -d backend`.

## Lỗi thường gặp

| Thông báo | Cách xử lý |
| :--- | :--- |
| `Cảnh báo Telegram đang TẮT` trong log Backend | Thiếu token hoặc chat ID, hoặc chưa chạy `docker compose up -d backend` sau khi sửa `.env` |
| `Biến môi trường ... sai định dạng` | Chép lại đầy đủ token hoặc chat ID, không có khoảng trắng ở giữa |
| `HTTP 401: Unauthorized` | Token sai hoặc đã bị thu hồi; lấy lại bằng lệnh `/token` của @BotFather |
| `HTTP 400: ... chat not found` | Sai chat ID, hoặc người nhận chưa bấm **Start** với bot |
| `HTTP 400: ... upgraded to a supergroup chat` | Nhóm đã đổi ID; để trống `TELEGRAM_CHAT_ID` và làm lại bước 3 |
| `HTTP 403` | Bot bị chặn hoặc bị xóa khỏi nhóm; thêm lại bot |
| `HTTP 409` | Bot đang được chương trình hoặc máy khác sử dụng; tắt bên kia hoặc tạo bot riêng cho hệ thống |
| `Không kết nối được tới Telegram` | Mạng chặn Telegram; đổi mạng hoặc dùng VPN trên máy chạy Docker |
