# Giám sát kho lạnh vaccine bằng IoT

## Nhóm thực hiện

Đồ án học phần IT4735 (IoT và Ứng dụng), Đại học Bách Khoa Hà Nội.

| Họ và tên | MSSV | Phụ trách chính |
| :--- | :---: | :--- |
| Trần Lê Ngọc Tâm | 202416346 | Thiết bị và firmware |
| Hoàng Thế Hiếu | 202400043 | Backend và cơ sở dữ liệu |
| Bùi Tuấn Đạt | 202400096 | Web dashboard |
| Đặng Bảo Quân | 202416319 | Quản lý dự án và tích hợp |

## Giới thiệu

Vaccine phải được giữ ở +2°C đến +8°C suốt quá trình lưu kho và vận chuyển. Chỉ cần một lần xe hỏng máy lạnh giữa đường là cả lô có thể phải bỏ, và nhật ký ghi tay thì ai cũng sửa lại được sau đó.

Nhóm làm một thiết bị ESP32 đặt trong thùng lạnh, đo nhiệt độ và độ ẩm mỗi 10 giây rồi gửi về máy chủ. Người quản lý xem số liệu trên web và nhận tin nhắn Telegram khi có sự cố.

![Dashboard đang cảnh báo nhiệt độ vượt ngưỡng](docs/images/dashboard.png)

*Dashboard chạy với dữ liệu mô phỏng: nhiệt độ vừa vọt lên 10,15°C, dấu ✕ trên biểu đồ là một bản ghi bị sửa số liệu.*

Hệ thống xử lý ba tình huống:

- **Nhiệt độ ra ngoài ngưỡng:** còi và đèn bật ngay tại thùng, web báo đỏ, điện thoại nhận tin.
- **Mất mạng giữa đường:** thiết bị ghi vào thẻ nhớ, có mạng thì tự gửi bù, không bị trùng.
- **Có người sửa số liệu:** mỗi lần đo đều được thiết bị ký số. Số bị sửa sẽ không khớp chữ ký và bị gắn nhãn `TAMPERED`. Dữ liệu đã lưu cũng không sửa hay xóa được bằng lệnh thông thường.

```mermaid
flowchart LR
    A["Thiết bị ESP32<br/>trong thùng lạnh"] -->|Wi-Fi| B["Máy chủ<br/>kiểm tra chữ ký, lưu trữ"]
    B --> C["Web dashboard"]
    B --> D["Tin nhắn Telegram"]
```

Dữ liệu chỉ đi một chiều từ thiết bị về máy chủ. Ngưỡng cài sẵn là ngưỡng vaccine; phần thủy hải sản đông lạnh (-20°C đến -40°C) nằm trong phạm vi đề tài nhưng firmware chưa hỗ trợ.

Xem hệ thống chạy trên mạch thật trong [video demo](https://drive.google.com/drive/folders/10hPGyCS2yaN1mbGYFDPPzhpIhZmluPCI) (gần 13 phút), hoặc đọc [báo cáo đồ án](docs/05_final_report/final_report.pdf).

## Chạy thử trên máy của bạn

Bạn không cần mạch thật. Bốn bước dưới đây dùng một phần mềm mô phỏng thay cho thiết bị. Nếu có sẵn linh kiện, làm xong bước 2 thì chuyển sang [phần dùng mạch thật](#dùng-mạch-thật).

### Cần cài trước

- [Git](https://git-scm.com/downloads)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/), đã mở và đang chạy
- [Python](https://www.python.org/downloads/) 3.9 trở lên, để chạy phần mềm mô phỏng

### Bước 1: Tải mã nguồn

```bash
git clone https://github.com/UFOsonzz/IOT-2026.1.git
cd IOT-2026.1
```

Tạo file cấu hình từ file mẫu. Các giá trị có sẵn đủ để chạy thử, chưa cần sửa gì.

macOS, Linux:

```bash
cp .env.example .env
```

Windows:

```bat
copy .env.example .env
```

### Bước 2: Bật máy chủ và web

```bash
docker compose up -d --build
```

Lần đầu sẽ lâu hơn vì Docker phải tải các thành phần về. Chạy xong, kiểm tra bằng `docker compose ps`: phải thấy đủ bốn dòng `gsp-mosquitto`, `gsp-timescaledb`, `gsp-backend`, `gsp-web` ở trạng thái `Up`.

Mở <http://localhost:5173>. Lúc này web báo `Offline` và chưa có số liệu, vì chưa có thiết bị nào gửi.

### Bước 3: Bật thiết bị mô phỏng

Giữ máy chủ đang chạy, mở terminal tại thư mục dự án:

macOS, Linux:

```bash
./run_simulator_mac.sh
```

Windows (hoặc nhấp đúp vào file):

```bat
.\run_simulator_win.bat
```

Script tự cài thư viện, đăng ký thiết bị với máy chủ rồi mở cửa sổ mô phỏng. Trong terminal phải có dòng `Đã đăng ký public key` hoặc `đã đăng ký đúng khóa này`. Nếu không thấy, đóng cửa sổ và xem [Gặp trục trặc](#gặp-trục-trặc), vì mọi số liệu gửi đi lúc này đều bị coi là giả mạo.

### Bước 4: Kiểm tra kết quả

Quay lại web. Dựng thành công khi trạng thái chuyển sang `Online`, số liệu tự cập nhật và cột **Chữ ký** của bảng ghi `Verified`.

Sau đó thử từng tình huống trong cửa sổ mô phỏng:

| Bạn làm | Web sẽ hiện |
| :--- | :--- |
| Bấm **Vượt ngưỡng** | Nhiệt độ chuyển đỏ, có khung cảnh báo ở đầu trang |
| Bấm **Chuẩn Vaccine** | Nhiệt độ về mức an toàn |
| Tắt **Kết nối Wi-Fi**, chờ một lúc rồi bật lại | `Offline`, sau đó `Online` và các bản ghi bị thiếu được gửi bù |
| Bấm **Bắn 1 gói MITM Tampered ngay** | Thêm một bản ghi nhãn đỏ `TAMPERED` |
| Trên web, bấm **Kiểm toán chuỗi chữ ký GSP** | Số bản ghi hợp lệ và số bản ghi bị sửa |

Dùng xong thì tắt bằng `docker compose down`. Số liệu vẫn được giữ cho lần sau.

## Dùng mạch thật

![Mạch ESP32 lắp trên breadboard và đang đo](docs/images/device_assembled.jpg)

*Breadboard trên là thiết bị ESP32-S3. Breadboard dưới là Arduino Nano đóng vai cảm biến: vặn biến trở để đổi nhiệt độ khi thử nghiệm. Đèn LED trên mạch mô phỏng còi báo động.*

Tối thiểu cần một board ESP32 hoặc ESP32-S3 và cảm biến SHT30 hoặc SHT40. Chưa có cảm biến, hoặc muốn tự chỉnh nhiệt độ để thử cảnh báo, thì dùng [Arduino Nano giả lập SHT40](tools/sht40_emulator/README.md) như trong ảnh. Bản đầy đủ có thêm đồng hồ thời gian thực, màn hình, thẻ nhớ, còi và pin dự phòng, tổng khoảng 535.000 đồng ([danh sách mua](docs/01_technical_dossier/02_bom_hardware_selection.md)).

Hướng dẫn từ đấu dây, nạp chương trình tới kết nối Wi-Fi: **[Dựng thiết bị thật](docs/04_user_guides/hardware_setup.md)**.

## Nhận cảnh báo qua Telegram

Phần này không bắt buộc. Bạn tạo một bot Telegram riêng, điền hai dòng vào `.env` là nhận được tin khi nhiệt độ vượt ngưỡng hoặc có số liệu bị sửa. Có thể nhắn `/nhietdo` cho bot để hỏi nhiệt độ hiện tại.

Xem **[Cài đặt cảnh báo Telegram](docs/04_user_guides/telegram_setup.md)**.

## Gặp trục trặc

| Hiện tượng | Cách xử lý |
| :--- | :--- |
| `Cannot connect to the Docker daemon` | Mở Docker Desktop, chờ chạy xong rồi thử lại |
| `port is already allocated` | Một chương trình khác đang dùng cổng 1883, 5432, 8000, 5173 hoặc 8888. Tắt chương trình đó rồi chạy lại bước 2 |
| Mọi bản ghi đều `TAMPERED` | Thiết bị chưa được đăng ký. Tắt cửa sổ mô phỏng, kiểm tra `docker compose ps`, rồi chạy lại bước 3. Bản ghi cũ giữ nguyên nhãn |
| `đang dùng một khóa khác` | Máy chủ đang nhận một thiết bị khác, ví dụ mạch thật. Xem [cách chuyển thiết bị](docs/04_user_guides/simulator_and_docker.md#chuyển-giữa-mô-phỏng-và-mạch-thật) |
| `No module named 'tkinter'` | Ubuntu, Debian: `sudo apt install python3-tk python3-venv`. macOS dùng Homebrew: `brew install python-tk`. Hoặc dùng [bản dòng lệnh](docs/04_user_guides/simulator_and_docker.md#mô-phỏng-bằng-dòng-lệnh) |
| Web mở được nhưng không có số liệu | Xem lỗi bằng `docker compose logs backend` |
| Muốn làm lại từ đầu | `docker compose down -v` rồi làm lại từ bước 2. Lệnh này **xóa toàn bộ** số liệu đã lưu |

Lỗi khi dùng mạch thật nằm trong [hồ sơ bàn giao](docs/02_testing_and_handover/handover_dossier.md#5-xử-lý-sự-cố-thường-gặp).

## Trong repo có gì

| Thư mục | Nội dung |
| :--- | :--- |
| [firmware/](firmware/) | Chương trình chạy trên ESP32 |
| [backend/](backend/) | Máy chủ: nhận số liệu, kiểm tra chữ ký, gửi cảnh báo |
| [web/](web/) | Trang dashboard |
| [tools/](tools/) | Phần mềm mô phỏng thiết bị, và mạch Nano giả lập cảm biến |
| [infra/](infra/) | Cấu hình cơ sở dữ liệu và kênh truyền tin |
| [docs/](docs/) | Tài liệu của đồ án |

Muốn tìm hiểu sâu hơn, bắt đầu từ:

- [Kiến trúc hệ thống](docs/01_technical_dossier/03_system_architecture.md) và [lý do chọn từng thành phần](docs/01_technical_dossier/01_requirements_and_econ.md)
- [Định dạng dữ liệu và API](docs/01_technical_dossier/06_api_spec.md); khi hệ thống đang chạy, thử API tại <http://localhost:8000/docs>
- [Kịch bản demo](docs/01_technical_dossier/07_ui_and_demo_script.md) và [kết quả kiểm thử](docs/02_testing_and_handover/test_plan_and_report.md)
- [Những lỗi nhóm đã gặp](docs/01_technical_dossier/08_error_and_lesson_log.md)

Cấu hình trong repo dùng để học và demo: mật khẩu là mật khẩu mẫu, kênh nhận số liệu chưa yêu cầu đăng nhập. Đừng mở các cổng này ra Internet.
