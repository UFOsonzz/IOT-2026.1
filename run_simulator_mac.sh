#!/bin/bash
echo "=== Khởi chạy GSP Simulator trên macOS/Linux ==="

cd "$(dirname "$0")"

# 1. Tạo môi trường ảo nếu chưa tồn tại
if [ ! -d ".venv" ]; then
    echo "-> Đang tạo môi trường ảo .venv..."
    python3 -m venv .venv
fi

# 2. Kích hoạt môi trường ảo
echo "-> Đang kích hoạt môi trường ảo..."
source .venv/bin/activate

# 3. Cài đặt thư viện
echo "-> Đang cài đặt thư viện paho-mqtt..."
pip install --upgrade pip --quiet
pip install paho-mqtt customtkinter cryptography --quiet

# 4. Đăng ký public key của Simulator với Backend (không tự ghi đè khóa của mạch thật)
echo "-> Đang đăng ký public key của Simulator..."
python tools/device_identity.py "${DEVICE_ID:-GSP-TRUCK-01}" \
    | docker compose exec -T backend python -m app.register_device_key "${DEVICE_ID:-GSP-TRUCK-01}" \
    || echo "   Chưa đăng ký được khóa: bản tin sẽ bị đánh dấu TAMPERED (xem README, phần Gặp trục trặc)."

# 5. Chạy kịch bản giả lập
echo "-> Đang chạy Simulator..."
python tools/gui_simulator.py
