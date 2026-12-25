# Hệ thống IoT Giám sát chuỗi cung ứng lạnh tuân thủ GSP

Đồ án học phần **IT4735 - IoT và Ứng dụng** — Đại học Bách Khoa Hà Nội.  
Hệ thống giám sát chuỗi cung ứng lạnh tuân thủ chuẩn GSP cho Vaccine (+2.0°C đến +8.0°C) và Thủy hải sản đông lạnh (-20.0°C đến -40.0°C).

---

## Thành viên nhóm

| STT | Họ và tên | MSSV | Phụ trách chính |
| :---: | :--- | :---: | :--- |
| 1 | Trần Lê Ngọc Tâm | 202416346 | Thiết bị và firmware |
| 2 | Hoàng Thế Hiếu | 202400043 | Backend và CSDL |
| 3 | Bùi Tuấn Đạt | 202400096 | Frontend dashboard |
| 4 | Đặng Bảo Quân | 202416319 | Quản lý dự án và tích hợp |

---

## 1. Tổng quan kiến trúc

1. **Kiến trúc Một chiều (Unidirectional):** Thiết bị biên ESP32 chỉ đọc cảm biến, băm SHA-256, ký ECDSA secp256r1 bằng private key sinh trên chip và đẩy dữ liệu lên Broker; **KHÔNG** mở kênh nhận lệnh điều khiển từ xa nhằm đảm bảo tính chống chối bỏ.
2. **Dữ liệu Chuỗi thời gian Bất biến (Append-Only & Immutable):** Bảng `telemetry_logs` trên TimescaleDB được khóa cứng thao tác `UPDATE` và `DELETE` ở tầng Engine của cơ sở dữ liệu bằng Trigger `trg_immutable_telemetry` (mã lỗi SQLSTATE `42501`).
3. **Đồng bộ bù Không trùng lặp (Idempotent Auto-Sync):** Khi mất mạng, bản ghi được lưu ra thẻ MicroSD và tự đẩy bù khi có mạng lại (MQTT QoS 1). CSDL chống trùng lặp bằng khóa chính kép `ON CONFLICT (device_id, ts_rtc) DO NOTHING`.
4. **Đa nhiệm 2 Lõi trên ESP32:**
   - **Core 0:** Đọc cảm biến, kiểm tra ngưỡng GSP, kích hoạt Relay bật còi/đèn tại chỗ tức thời, xử lý nút nhấn HMI, băm SHA-256 và tính toán ECDSA.
   - **Core 1:** Quản lý kết nối Wi-Fi (3 chế độ + Captive Portal + UDP Auto-Discovery), duy trì MQTT Keep-Alive + Di chúc LWT gửi dữ liệu từ Queue, ghi đệm MicroSD và Auto-Sync.

---

## 2. Cấu trúc Thư mục

```text
IOT-2026.1/
├── .env.example
├── .gitignore
├── README.md
├── docker-compose.yml
├── run_simulator_mac.sh                       # Script tự động chạy GUI Simulator trên macOS/Linux
├── run_simulator_win.bat                      # Script tự động chạy GUI Simulator trên Windows
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt                   # Thư viện kiểm thử (pytest)
│   ├── tests/                                 # Kiểm thử chữ ký, MQTT worker, API, Telegram và SQL
│   └── app/
│       ├── alert_messages.py                  # Nội dung tin nhắn Telegram
│       ├── command_replies.py                 # Nội dung trả lời lệnh tra cứu Telegram
│       ├── csv_export.py                      # Xuất lịch sử đo ra CSV
│       ├── db.py                              # Kết nối TimescaleDB, lọc thời gian, phân trang con trỏ, audit_logs
│       ├── late_violations.py                 # Gộp vi phạm gửi trễ thành một tin tóm tắt
│       ├── main.py                            # FastAPI REST API (chỉ đọc), WebSocket & UDP Discovery (8888/udp)
│       ├── mqtt_worker.py                     # MQTT Subscriber (QoS 1)
│       ├── register_device_key.py             # Lệnh đăng ký public key của thiết bị
│       ├── signature.py                       # Chuỗi chuẩn hóa, SHA-256 và xác thực ECDSA secp256r1
│       ├── status_queries.py                  # Truy vấn chỉ đọc cho lệnh tra cứu Telegram
│       ├── telegram_client.py                 # Cấu hình và lời gọi Telegram Bot API
│       ├── telegram_commands.py               # Nhận lệnh tra cứu từ Telegram (long polling)
│       ├── telegram_notifier.py               # Hàng đợi, gộp tin lặp và thử lại
│       └── telegram_setup.py                  # Lệnh kiểm tra bot, tìm chat ID, gửi tin thử
├── docs/
│   ├── 01_technical_dossier/                  # Hồ sơ kỹ thuật (8 hạng mục cốt lõi)
│   │   ├── 01_requirements_and_econ.md        # Đặc tả yêu cầu FR/NFR & Phân tích kinh tế TCO/ROI
│   │   ├── 02_bom_hardware_selection.md       # Lựa chọn cảm biến & Danh mục vật tư (BOM)
│   │   ├── 03_system_architecture.md          # Kiến trúc 4 lớp & Lập luận chọn giao thức
│   │   ├── 04_hardware_wiring.md              # Sơ đồ đấu nối phần cứng & Bảng gán chân ESP32
│   │   ├── 05_database_schema.md              # Lược đồ CSDL 4 bảng & Chiến lược đánh chỉ số (Index)
│   │   ├── 06_api_spec.md                     # Hợp đồng dữ liệu MQTT, Canonical String & Đặc tả REST/WS API
│   │   ├── 06_postman_collection.json         # Bộ kiểm thử tự động REST API trên Postman
│   │   ├── 07_ui_and_demo_script.md           # Thiết kế giao diện & Kịch bản Demo 5 bước
│   │   └── 08_error_and_lesson_log.md         # Nhật ký lỗi kỹ thuật và bài học kinh nghiệm
│   ├── 02_testing_and_handover/               # Hồ sơ kiểm thử & Bàn giao
│   │   ├── handover_dossier.md                # Hồ sơ bàn giao hệ thống & Checklist an toàn thông tin
│   │   ├── rubric_self_assessment.md          # Bản tự đánh giá theo Rubric học phần
│   │   ├── test_plan_and_report.md            # Kế hoạch & Báo cáo kiểm thử 3 mức + 4 kịch bản bất lợi
│   │   └── trial_run_7days_log.md             # Nhật ký vận hành thử 7 ngày & 3 chỉ tiêu độ tin cậy
│   └── 03_project_management/                 # Hồ sơ quản lý dự án
│       ├── git_workflow_and_collaboration.md  # Quy trình Git, phân nhánh & tiêu chuẩn hoàn thành (DoD)
│       ├── meeting_minutes.md                 # Biên bản họp nhóm định kỳ
│       ├── product_backlog.md                 # Quản lý Product Backlog theo từng Sprint
│       ├── progress_reports.md                # Báo cáo tiến độ theo giai đoạn
│       ├── risk_register.md                   # Sổ đăng ký và quản trị rủi ro (Risk Register)
│       └── schedule_and_roles.md              # Kế hoạch tiến độ 15 tuần & Phân công vai trò
├── firmware/
│   ├── platformio.ini                         # Cấu hình PlatformIO cho ESP32 Classic và ESP32-S3
│   ├── include/                               # Module cấu hình, ngoại vi và codec
│   │   ├── app_config.h                       # Cấu hình Pinout theo chip và loại cảm biến
│   │   ├── app_types.h                        # Định nghĩa kiểu dữ liệu gói tin
│   │   ├── crypto_signer.h                    # Băm SHA-256, ký ECDSA và quản lý khóa trong NVS
│   │   ├── gsp_codec.h                        # Giải mã SHT30/SHT40, DS3231 và Debounce
│   │   ├── mqtt_service.h                     # Dịch vụ kết nối MQTT QoS 1 và LWT
│   │   ├── offline_buffer.h                   # Nhật ký CSV trên thẻ MicroSD và offset đồng bộ
│   │   ├── peripheral_manager.h               # Quản lý cảm biến, RTC, OLED, ngắt nút bấm
│   │   ├── portal_page.h                      # Giao diện Web Captive Portal
│   │   ├── sequence_store.h                   # Lưu seq_no trong NVS
│   │   ├── telemetry_csv.h                    # Mã hóa và giải mã bản ghi CSV
│   │   ├── telemetry_uplink.h                 # Chọn gửi trực tiếp hay ghi đệm, đẩy bù dữ liệu
│   │   └── wifi_manager.h                     # Quản lý kết nối WiFi 3 chế độ
│   ├── src/                                   # Triển khai mã nguồn firmware
│   └── test/host/                             # Unit test chạy trên máy tính (run_tests.sh)
├── infra/
│   ├── db/init.sql                            # Khởi tạo Hypertable TimescaleDB, Trigger bất biến & dữ liệu mẫu
│   └── mosquitto/mosquitto.conf               # Cấu hình Eclipse Mosquitto 2.x (Persistence & Queue)
├── tools/
│   ├── device_identity.py                     # Khóa và chữ ký ECDSA của thiết bị giả lập
│   ├── gui_simulator.py                       # Ứng dụng Desktop GUI mô phỏng phần cứng ESP32 & tấn công (HIL)
│   └── dummy_simulator.py                     # Công cụ CLI giả lập nhanh 5 kịch bản qua dòng lệnh
└── web/
    ├── Dockerfile
    ├── index.html
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    └── src/                                   # Giao diện React 18 + TypeScript + TailwindCSS v4
        ├── App.tsx
        ├── components/                        # Bộ lọc, biểu đồ và bảng nhật ký đo
        ├── hooks/                             # Kết nối WebSocket và trạng thái xem lịch sử
        ├── lib/                               # Gọi API, xử lý thời gian, tính toán biểu đồ và unit test
        ├── index.css
        ├── main.tsx
        └── types.ts
```

## 3. Hướng dẫn chạy Toàn bộ Hệ thống

### 3.1. Điều kiện tiên quyết

Để chạy trọn vẹn hệ sinh thái của đồ án, máy tính cần đáp ứng các yêu cầu sau:

1. **Docker & Docker Compose:** Đã cài đặt [Docker Desktop](https://www.docker.com/) hoặc Docker Engine + Docker Compose Plugin v2 (Linux) và Docker Daemon đang hoạt động.
    
2. **Giải phóng các cổng mạng trên máy host (để xung đột):**
    
    - `1883/tcp`: MQTT Broker (Eclipse Mosquitto)
        
    - `5432/tcp`: Cơ sở dữ liệu (TimescaleDB / PostgreSQL 16)
        
    - `8000/tcp`: Backend REST API và WebSocket (FastAPI)
        
    - `8888/udp`: Cổng UDP Broadcast Auto-Discovery (giúp ESP32 tự động tìm IP Server)
        
    - `5173/tcp`: Giao diện Web Dashboard (React + Vite)
        
3. **Nguồn phát dữ liệu IoT:**
    
    > Lệnh `docker compose up` chỉ khởi chạy _tầng Nền tảng Server và Web_ (Broker + DB + Backend + Frontend). Khi mới khởi chạy, hệ thống ở trạng thái **chờ**, thiết bị mẫu `GSP-TRUCK-01` sẽ hiển thị `OFFLINE (LWT)` trên Web.
    > 
    > Để kích hoạt luồng dữ liệu End-to-End, bạn có thể chọn 1 trong 2 nguồn:
    > 
    > - **Cách A (Kiểm thử & Demo bằng phần mềm mô phỏng):** Cài sẵn **Python 3.9+** (kèm `tkinter`) trên máy host để chạy ứng dụng Desktop GUI Simulator hoặc CLI Simulator (xem [Mục 4](https://www.google.com/search?q=%234-h%C6%B0%E1%BB%9Bng-d%E1%BA%ABn-ch%E1%BA%A1y-b%E1%BB%99-gi%E1%BA%A3-l%E1%BA%ADp-thi%E1%BA%BFt-b%E1%BB%8B-simulator)).
    >     
    > - **Cách B (Chạy với mạch phần cứng thực tế):** Cần mạch **ESP32 DevKit (ESP32-WROOM-32)**, cáp USB có dây dữ liệu (đúng đầu cắm của board) và tiện ích **PlatformIO** (xem [Mục 5](https://www.google.com/search?q=%235-h%C6%B0%E1%BB%9Bng-d%E1%BA%ABn-bi%C3%AAn-d%E1%BB%8Bch-v%C3%A0-n%E1%BA%A1p-firmware-cho-esp32-s3)).
    >     
    

### 3.2. Khởi chạy Server và Web bằng một lệnh

#### Bước 1: Chuẩn bị file biến môi trường

Tại thư mục gốc của dự án, sao chép `.env.example` thành `.env`:

Bash

```
test -f .env || cp .env.example .env
```

Mặc định file `.env.example` đã cấu hình sẵn các thông số đồng bộ để chạy ngay. Nếu tùy chỉnh `POSTGRES_USER`, `POSTGRES_PASSWORD` hoặc `POSTGRES_DB`, hãy cập nhật tương ứng biến `DATABASE_URL`.

#### Bước 2: Build và khởi chạy 4 container

Chạy lệnh sau tại thư mục gốc của dự án:

Bash

```
docker compose up -d --build
```

#### Bước 3: Kiểm tra trạng thái các dịch vụ

Bash

```
docker compose ps
```

Khi khởi chạy thành công, cả 4 container sẽ ở trạng thái `Up` (và `healthy` đối với TimescaleDB):

|**Tên Container**|**Dịch vụ**|**Cổng ánh xạ**|**Trạng thái mong đợi**|
|---|---|---|---|
|`gsp-mosquitto`|Eclipse Mosquitto 2.x MQTT Broker|`localhost:1883`|Up|
|`gsp-timescaledb`|CSDL TimescaleDB (PostgreSQL 16)|`localhost:5432`|Up (healthy)|
|`gsp-backend`|FastAPI REST + WebSocket + MQTT Worker + UDP Discovery|`localhost:8000` (TCP), `8888` (UDP)|Up|
|`gsp-web`|React + TypeScript + TailwindCSS v4 Dashboard|`localhost:5173`|Up|

#### Bước 4: Truy cập các điểm dịch vụ

- **Giao diện Web Dashboard:** [http://localhost:5173](http://localhost:5173/)
    
- **Tài liệu API Backend (Swagger UI):** [http://localhost:8000/docs](http://localhost:8000/docs)
    
- **Địa chỉ kết nối MQTT Broker:** `localhost:1883`
    
- **Địa chỉ kết nối TimescaleDB:** `localhost:5432`
    

### 3.3. Các lệnh Quản trị Docker thường dùng

- Xem toàn bộ log thời gian thực:
    
    Bash
    
    ```
    docker compose logs -f
    ```
    
- Xem log riêng của từng dịch vụ (ví dụ `backend` hoặc `mosquitto`):
    
    Bash
    
    ```
    docker compose logs -f backend
    docker compose logs -f mosquitto
    ```
    
- Khởi động lại dịch vụ:
    
    Bash
    
    ```
    docker compose restart
    # hoặc chỉ khởi động lại backend
    docker compose restart backend
    ```
    
- Dừng toàn bộ hệ thống (giữ nguyên dữ liệu CSDL):
    
    Bash
    
    ```
    docker compose down
    ```
    
- Dừng và xóa sạch dữ liệu Docker Volume (Reset CSDL về trạng thái khởi tạo):
    
    Bash
    
    ```
    docker compose down -v
    ```
    

## 4. Hướng dẫn chạy Bộ giả lập thiết bị (Simulator)

Dự án cung cấp **2 công cụ giả lập** trong thư mục `tools/` để kiểm thử toàn bộ luồng **MQTT $\rightarrow$ FastAPI $\rightarrow$ TimescaleDB $\rightarrow$ WebSocket $\rightarrow$ React UI** mà không cần cắm mạch phần cứng:

### 4.1. Chạy ứng dụng Desktop GUI Simulator (`tools/gui_simulator.py`) - Khuyên dùng

Ứng dụng giao diện đồ họa (dùng `customtkinter`) mô phỏng trực quan phần cứng ESP32-WROOM-32: màn hình OLED SSD1306, thanh trượt chỉnh nhiệt độ/độ ẩm SHT30, xả pin dự phòng 18650 khi rút nguồn 5V, ngắt Wi-Fi ghi đệm ra file thẻ nhớ thật (`tools/sd_card_buffer.csv`), rút thẻ nhớ sửa lậu dữ liệu (Tampering Lab) và đẩy bù tự động (Auto-Sync).

- **Trên Windows:** Mở Command Prompt / PowerShell tại thư mục gốc và chạy (hoặc nhấp đúp vào file):
    
    DOS
    
    ```
    run_simulator_win.bat
    ```
    
- **Trên macOS / Linux:** Mở Terminal tại thư mục gốc và chạy:
    
    Bash
    
    ```
    chmod +x run_simulator_mac.sh
    ./run_simulator_mac.sh
    ```
    

_(Script sẽ tự động tạo môi trường ảo `.venv`, cài đặt thư viện, đăng ký public key của Simulator với Backend và mở cửa sổ GUI. Cần chạy `docker compose up` trước.)_

### 4.2. Chạy công cụ CLI Simulator trên dòng lệnh (`tools/dummy_simulator.py`)

Nếu chạy trên môi trường không có giao diện đồ họa (hoặc thiếu thư viện `tkinter` của hệ điều hành), bạn có thể chạy công cụ menu dòng lệnh hỗ trợ đầy đủ 5 kịch bản kiểm thử:

Bash

```
source .venv/bin/activate  # Trên Windows: .venv\Scripts\activate
pip install paho-mqtt cryptography

# Làm một lần: đăng ký public key của Simulator
python tools/device_identity.py GSP-TRUCK-01 | docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01

python tools/dummy_simulator.py --mode interactive
# Hoặc chạy tự động xoay vòng kịch bản mỗi 3 giây:
python tools/dummy_simulator.py --mode auto --interval 3.0
```

> **Mỗi `device_id` chỉ có một public key.** Nếu đã đăng ký khóa của mạch thật cho `GSP-TRUCK-01`, lệnh trên sẽ từ chối ghi đè. Thêm `--replace` khi muốn chuyển sang Simulator, và đăng ký lại khóa của mạch khi chuyển về. Bản ghi gửi trước khi đăng ký khóa bị đánh dấu `TAMPERED` và không sửa lại được.

### 4.3. Quan sát kết quả trên Web Dashboard (`http://localhost:5173`)

1. Trạng thái thiết bị chuyển sang **`THIẾT BỊ: ONLINE`** màu xanh lá.
    
2. Nhiệt độ, độ ẩm, điện áp pin 18650 và bảng nhật ký cập nhật trực tiếp qua WebSocket.
    
3. Khi nhiệt độ vượt ngưỡng (`> +8.0°C` hoặc `< +2.0°C`), giao diện phát cảnh báo nhấp nháy đỏ.
    
4. Khi thử nghiệm sửa lậu dữ liệu trên thẻ SD hoặc bắn gói tin MITM, bản ghi bị gắn nhãn đỏ **`TAMPERED`**.
    
5. Nhấn nút **"Kiểm toán chuỗi chữ ký GSP"** ở góc trên bên phải để gọi API `/api/v1/devices/GSP-TRUCK-01/verify-chain` đối soát tính toàn vẹn của toàn bộ lịch sử dữ liệu.
    
6. Dùng thanh bộ lọc để chọn thiết bị, khoảng thời gian và số dòng. Ba biểu đồ và bảng cùng hiển thị một tập bản ghi; nút **"Cũ hơn" / "Mới hơn"** chuyển trang.
    
7. Nút **"Xuất CSV"** tải mọi bản ghi trong khoảng thời gian đang lọc. Định dạng file: [06_api_spec.md](docs/01_technical_dossier/06_api_spec.md).
    

## 5. Hướng dẫn Biên dịch và Nạp Firmware

Firmware hỗ trợ **ESP32 Classic** (`esp32dev`) và **ESP32-S3** (`esp32s3`), tương thích cảm biến **SHT30** và **SHT40**. Cấu hình mạng được lưu trong NVS Flash, quản lý qua Captive Portal.

### Cấu hình phần cứng trong `platformio.ini`

Thiết lập chip và cảm biến trực tiếp trong `firmware/platformio.ini`:
- **Chọn chip:** `default_envs = esp32dev` (ESP32 Classic) hoặc `default_envs = esp32s3` (ESP32-S3).
- **Chọn cảm biến:** Sửa cờ `build_flags` thành `-D SENSOR_TYPE_SHT40` (mặc định) hoặc `-D SENSOR_TYPE_SHT30`.

### Bước 1: Biên dịch và nạp firmware

Sử dụng PlatformIO CLI hoặc Extension trên VS Code:

```bash
cd firmware

# Biên dịch kiểm tra mã nguồn:
pio run -e esp32dev          # Dành cho ESP32 Classic
pio run -e esp32s3           # Dành cho ESP32-S3

# Nạp firmware và mở Serial Monitor (115200 baud):
pio run -e esp32dev --target upload --target monitor
# Hoặc với ESP32-S3:
pio run -e esp32s3 --target upload --target monitor
```

### Bước 2: Đăng ký public key của mạch

Lần khởi động đầu tiên, mạch tự sinh cặp khóa ECDSA và lưu vào NVS. Đăng ký khóa **trước khi cấu hình WiFi**:

1. Gõ `PUBKEY` trong Serial Monitor.
2. Lưu phần từ `-----BEGIN PUBLIC KEY-----` đến `-----END PUBLIC KEY-----` vào file `device_public.pem`.
3. Chạy tại thư mục gốc của dự án:

```bash
docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01 < device_public.pem
```

Trên PowerShell, dùng `Get-Content device_public.pem | docker compose exec -T backend python -m app.register_device_key GSP-TRUCK-01`.

Khóa và `seq_no` được giữ nguyên khi nạp lại firmware hoặc reset WiFi. Lệnh `pio run -t erase` xóa cả hai.

### Bước 3: Chọn kịch bản kết nối mạng WiFi và MQTT Broker

Khi nạp code lần đầu hoặc nhấn giữ nút **`BOOT (GPIO0)` trong 5 giây**, mạch phát Access Point **`GSP-ESP32-XXXX`**:

- **Option 3 (AP Direct):** Kết nối máy tính chạy Docker vào WiFi `GSP-ESP32-XXXX`. ESP32 tự động gửi dữ liệu MQTT về `192.168.4.2:1883`.
- **Option 1 (WiFi chung):** Kết nối vào `GSP-ESP32-XXXX`, truy cập `http://192.168.4.1`, chọn WiFi, nhập mật khẩu và lưu. ESP32 phát UDP Broadcast cổng 8888 để tìm IP Server.
- **Option 2 (Hotspot máy tính):** Mở `http://192.168.4.1`, chọn Option 2 khi ESP32 kết nối vào Hotspot phát từ máy tính chạy Docker. Mạch lấy IP Gateway làm địa chỉ MQTT Broker.

## 6. Cấu hình cảnh báo Telegram

Backend nhắn tin khi nhiệt độ vượt ngưỡng hoặc phát hiện dữ liệu giả mạo. Bỏ qua mục này nếu không cần; hệ thống vẫn chạy bình thường khi để trống cấu hình.

### Bước 1: Tạo bot

1. Trong Telegram, tìm **@BotFather** (có dấu tích xanh) và bấm **Start**.
2. Gửi `/newbot`, nhập tên hiển thị (VD: `GSP Cold Chain`), rồi nhập username kết thúc bằng `bot` (VD: `gsp_coldchain_nhom1_bot`).
3. BotFather trả về token dạng `1234567890:AAH...`. Ai có token đều điều khiển được bot, nên không gửi token vào nhóm chat và không commit lên Git.

### Bước 2: Điền token

Thêm vào file `.env` ở thư mục gốc (file `.env` tạo từ trước Sprint 3 chưa có các dòng này):

```bash
TELEGRAM_BOT_TOKEN=1234567890:AAH...
TELEGRAM_CHAT_ID=
```

Nạp lại cấu hình:

```bash
docker compose up -d backend
```

> Dùng `up -d`, không dùng `restart`: lệnh `restart` không đọc lại `.env`.

### Bước 3: Lấy chat ID

Chọn nơi nhận tin:

- **Một người:** Mở bot vừa tạo và bấm **Start**.
- **Cả nhóm trực:** Tạo nhóm Telegram, thêm bot vào nhóm, rồi gửi `/start@<username_của_bot>` trong nhóm.

Chạy lệnh sau để xem chat ID:

```bash
docker compose exec backend python -m app.telegram_setup
```

Chép dòng `TELEGRAM_CHAT_ID=...` vào `.env`. ID của nhóm là số âm, giữ nguyên dấu `-`.

### Bước 4: Gửi tin thử

```bash
docker compose up -d backend
docker compose exec backend python -m app.telegram_setup
```

Điện thoại nhận được tin "✅ Hệ thống GSP Cold-Chain đã kết nối Telegram thành công." là đã cấu hình đúng. Sau đó thử cảnh báo thật: nhấn BTN3 trên mạch, hoặc chọn kịch bản `2` (quá nhiệt) và `4` (giả mạo) trong CLI Simulator.

### Lệnh tra cứu

Gửi lệnh cho bot, hoặc gõ `/` để chọn từ menu. Các lệnh chỉ xem dữ liệu, không điều khiển thiết bị.

| Lệnh | Thông tin trả về |
| :--- | :--- |
| `/nhietdo` | Nhiệt độ, độ ẩm mới nhất, so với ngưỡng của thiết bị; cảnh báo nếu số liệu cũ hơn 2 phút |
| `/trangthai` | Online/Offline, lần liên lạc cuối, điện áp pin, phiên bản firmware khai báo trong bảng `devices` |
| `/canhbao` | 5 cảnh báo nhiệt độ gần nhất |
| `/homnay` | Nhiệt độ thấp nhất, cao nhất, trung bình và số lần đo ngoài ngưỡng từ 0 giờ (giờ Việt Nam) |
| `/xacthuc` | Số bản ghi có chữ ký hợp lệ, không hợp lệ và lần nghi giả mạo gần nhất |
| `/help` | Danh sách lệnh |

Bot chỉ trả lời cuộc trò chuyện `TELEGRAM_CHAT_ID`; nếu đó là nhóm, mọi thành viên đều tra cứu được. Lệnh gửi lúc Backend ngừng quá 5 phút sẽ bị bỏ qua. Mỗi bot chỉ chạy được với một Backend tại một thời điểm.

### Tần suất gửi

Thiết bị báo động lặp lại mỗi 10 giây trong suốt thời gian vượt ngưỡng. Để không làm phiền người trực, mỗi loại sự cố của một thiết bị chỉ gửi một tin trong 300 giây; tin sau ghi số cảnh báo đã gộp. Khi demo, giảm khoảng này trong `.env` (`TELEGRAM_COOLDOWN_SECONDS=30`) rồi chạy lại `docker compose up -d backend`.

### Lỗi thường gặp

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
