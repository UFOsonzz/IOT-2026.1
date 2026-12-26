@echo off
title GSP Simulator
echo === Khoi chay GSP Simulator tren Windows ===

REM Chuyển đến thư mục gốc của dự án (nơi chứa file này)
cd /d "%~dp0"

REM 1. Tạo môi trường ảo nếu chưa tồn tại
if not exist ".venv\" (
    echo -^> Dang tao moi truong ao .venv...
    python -m venv .venv
)

REM 2. Kích hoạt môi trường ảo
echo -^> Dang kich hoat moi truong ao...
call .venv\Scripts\activate

REM 3. Cài đặt thư viện
echo -^> Dang cai dat thu vien paho-mqtt...
python -m pip install --upgrade pip --quiet
pip install paho-mqtt customtkinter cryptography --quiet

REM 4. Đăng ký public key của Simulator với Backend (không tự ghi đè khóa của mạch thật)
echo -^> Dang dang ky public key cua Simulator...
if not defined DEVICE_ID set DEVICE_ID=GSP-TRUCK-01
python tools\device_identity.py "%DEVICE_ID%" | docker compose exec -T backend python -m app.register_device_key "%DEVICE_ID%"
if errorlevel 1 echo    Chua dang ky duoc khoa: ban tin se bi danh dau TAMPERED ^(xem README, phan Gap truc trac^).

REM 5. Chạy kịch bản giả lập
echo -^> Dang chay Simulator...
python tools\gui_simulator.py

pause