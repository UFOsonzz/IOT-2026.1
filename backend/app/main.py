import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from itertools import chain
from typing import Callable, Iterator, Optional

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.csv_export import export_filename, stream_csv
from app.db import (
    MAX_PAGE_SIZE,
    get_device_telemetry,
    get_devices,
    iter_device_telemetry,
    parse_timestamp,
)
from app.mqtt_worker import GSPMqttWorker
from app.sequence_gaps import audit_device_chain, find_sequence_gaps
from app.telegram_client import TelegramConfig
from app.telegram_commands import TelegramCommandBot
from app.telegram_notifier import TelegramNotifier

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("gsp.api")


class RealtimeConnectionManager:
    """Quản lý danh sách các kết nối WebSocket đang mở từ giao diện React Dashboard."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info("WebSocket client đã kết nối. Tổng số kết nối: %d", len(self.active_connections))

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info("WebSocket client đã ngắt kết nối. Còn lại: %d", len(self.active_connections))

    async def broadcast(self, message: dict) -> None:
        if not self.active_connections:
            return
        encoded_msg = jsonable_encoder(message)
        stale_connections: list[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_json(encoded_msg)
            except Exception:
                stale_connections.append(connection)
        for stale in stale_connections:
            self.disconnect(stale)


ws_manager = RealtimeConnectionManager()
mqtt_event_queue: asyncio.Queue = asyncio.Queue()


async def broadcast_worker(queue: asyncio.Queue) -> None:
    """Tác vụ nền đọc sự kiện từ asyncio.Queue và phát trực tiếp tới mọi WebSocket clients."""
    logger.info("Khởi chạy tác vụ nền phát dữ liệu Realtime WebSocket...")
    while True:
        try:
            event = await queue.get()
            await ws_manager.broadcast(event)
            queue.task_done()
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Lỗi trong tác vụ broadcast_worker: %s", exc)


class UdpDiscoveryProtocol(asyncio.DatagramProtocol):
    """Lắng nghe gói tin UDP Broadcast cổng 8888 từ ESP32-S3 và phản hồi nếu chọn Option 1."""

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        msg = data.decode("utf-8", errors="ignore").strip()
        if msg == "WHO_IS_IOT_SERVER" and hasattr(self, "transport"):
            self.transport.sendto(b"IOT_SERVER_HERE", addr)
            logger.info("Đã phản hồi UDP Auto-Discovery cho ESP32-S3 tại %s:%d", addr[0], addr[1])


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Vòng đời ứng dụng: khởi chạy MQTT Worker, UDP Discovery và trình phát WebSocket."""
    loop = asyncio.get_running_loop()
    telegram_config = TelegramConfig.from_env()
    notifier = TelegramNotifier(telegram_config)
    notifier.start()
    command_bot = TelegramCommandBot(telegram_config)
    command_bot.start()
    mqtt_worker = GSPMqttWorker(event_queue=mqtt_event_queue, loop=loop, notifier=notifier)
    mqtt_worker.start()

    udp_transport = None
    try:
        udp_transport, _ = await loop.create_datagram_endpoint(
            lambda: UdpDiscoveryProtocol(),
            local_addr=("0.0.0.0", 8888),
        )
        logger.info("Đang lắng nghe UDP Auto-Discovery trên cổng 8888/udp...")
    except Exception as exc:
        logger.warning("Không thể mở cổng UDP 8888: %s", exc)

    broadcaster_task = asyncio.create_task(broadcast_worker(mqtt_event_queue))
    try:
        yield
    finally:
        broadcaster_task.cancel()
        if udp_transport is not None:
            udp_transport.close()
        command_bot.stop()
        mqtt_worker.stop()
        notifier.stop()


app = FastAPI(
    title="GSP Cold Chain IoT Backend API",
    description=(
        "Hệ thống Backend giám sát vi khí hậu kho lạnh & xe tải đông lạnh tuân thủ GSP. "
        "Kiến trúc một chiều (Unidirectional) và bất biến (Append-Only)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Bật CORS cho phép ứng dụng Web Frontend (Vite/React) truy cập
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)


class ExportResponse(StreamingResponse):
    """Luôn gọi on_close khi kết thúc, kể cả khi trình duyệt bỏ dở, để trả lại kết nối CSDL."""

    def __init__(self, content: Iterator[str], on_close: Callable[[], None], **kwargs) -> None:
        super().__init__(content, **kwargs)
        self._on_close = on_close

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._on_close()


def _parse_time_param(name: str, value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return parse_timestamp(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Tham số '{name}' không hợp lệ, cần chuỗi ISO-8601 hoặc Unix epoch (giây)",
        ) from exc


def _parse_time_range(from_time: Optional[str], to_time: Optional[str]) -> tuple[Optional[datetime], Optional[datetime]]:
    from_ts = _parse_time_param("from", from_time)
    to_ts = _parse_time_param("to", to_time)
    if from_ts and to_ts and from_ts > to_ts:
        raise HTTPException(status_code=400, detail="Tham số 'from' phải trước hoặc bằng 'to'")
    return from_ts, to_ts


FROM_QUERY = Query(default=None, alias="from", description="Từ thời điểm ts_rtc, tính cả mốc này (ISO-8601)")
TO_QUERY = Query(default=None, alias="to", description="Đến thời điểm ts_rtc, tính cả mốc này (ISO-8601)")


@app.get("/api/v1/devices")
def api_get_devices():
    """
    Trả về danh sách thiết bị giám sát cùng thông số đo vi khí hậu mới nhất.
    """
    try:
        devices = get_devices()
        return jsonable_encoder({
            "count": len(devices),
            "items": devices,
        })
    except Exception as exc:
        logger.error("Lỗi truy vấn danh sách thiết bị: %s", exc)
        raise HTTPException(status_code=500, detail="Không thể truy vấn danh sách thiết bị") from exc


@app.get("/api/v1/devices/{device_id}/telemetry")
def api_get_device_telemetry(
    device_id: str,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE, description="Số bản ghi tối đa trên mỗi trang"),
    cursor: Optional[str] = Query(default=None, description="Con trỏ thời gian ts_rtc (ISO-8601 hoặc Unix epoch)"),
    from_time: Optional[str] = FROM_QUERY,
    to_time: Optional[str] = TO_QUERY,
):
    """
    Trả về lịch sử bản ghi đo của thiết bị theo phân trang con trỏ (Cursor-based Pagination),
    có thể giới hạn trong khoảng thời gian [from, to].
    """
    from_ts, to_ts = _parse_time_range(from_time, to_time)
    cursor_ts = _parse_time_param("cursor", cursor)
    try:
        records, has_more = get_device_telemetry(
            device_id=device_id, limit=limit, cursor_ts=cursor_ts, from_ts=from_ts, to_ts=to_ts
        )
        next_cursor = records[-1]["ts_rtc"].isoformat() if has_more else None

        return jsonable_encoder({
            "device_id": device_id,
            "count": len(records),
            "next_cursor": next_cursor,
            "items": records,
        })
    except Exception as exc:
        logger.error("Lỗi truy vấn lịch sử đo của thiết bị %s: %s", device_id, exc)
        raise HTTPException(status_code=500, detail="Không thể truy vấn lịch sử dữ liệu đo") from exc


@app.get("/api/v1/devices/{device_id}/telemetry/export")
def api_export_device_telemetry(
    device_id: str,
    from_time: Optional[str] = FROM_QUERY,
    to_time: Optional[str] = TO_QUERY,
):
    """
    Tải toàn bộ bản ghi trong khoảng [from, to] dưới dạng CSV, cũ nhất trước.
    """
    from_ts, to_ts = _parse_time_range(from_time, to_time)
    try:
        records = iter_device_telemetry(device_id, from_ts, to_ts)
        # Đọc trước một dòng để lỗi CSDL trả về 500 thay vì một file CSV bị cụt.
        first_rows = [record for record in [next(records, None)] if record is not None]
    except Exception as exc:
        logger.error("Lỗi xuất CSV của thiết bị %s: %s", device_id, exc)
        raise HTTPException(status_code=500, detail="Không thể xuất dữ liệu đo") from exc

    filename = export_filename(device_id, from_ts, to_ts)
    return ExportResponse(
        stream_csv(chain(first_rows, records)),
        on_close=records.close,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/v1/devices/{device_id}/gaps")
def api_get_sequence_gaps(
    device_id: str,
    from_time: Optional[str] = FROM_QUERY,
    to_time: Optional[str] = TO_QUERY,
):
    """
    Các khoảng seq_no bị thiếu trong khoảng [from, to]: bản ghi bị xóa khỏi thẻ nhớ hoặc mất trước khi kịp lưu.
    """
    from_ts, to_ts = _parse_time_range(from_time, to_time)
    try:
        return jsonable_encoder(find_sequence_gaps(device_id, from_ts, to_ts))
    except Exception as exc:
        logger.error("Lỗi tìm bản ghi bị thiếu của thiết bị %s: %s", device_id, exc)
        raise HTTPException(status_code=500, detail="Không thể kiểm tra bản ghi bị thiếu") from exc


@app.get("/api/v1/devices/{device_id}/verify-chain")
def api_verify_device_chain(device_id: str):
    """
    Kiểm tra tính toàn vẹn chữ ký số (SHA-256 + ECDSA) của toàn bộ chuỗi bản ghi thuộc thiết bị.
    Trả về tổng số bản ghi hợp lệ (sig_verified = true), bị giả mạo (sig_verified = false) và bị thiếu (nhảy seq_no).
    """
    try:
        verification_result = audit_device_chain(device_id)
        return jsonable_encoder(verification_result)
    except Exception as exc:
        logger.error("Lỗi kiểm tra chuỗi chữ ký của thiết bị %s: %s", device_id, exc)
        raise HTTPException(status_code=500, detail="Không thể xác thực chuỗi dữ liệu của thiết bị") from exc


@app.websocket("/ws/realtime")
async def websocket_realtime_endpoint(websocket: WebSocket):
    """
    Kênh WebSocket đẩy dữ liệu thời gian thực (telemetry, sync, alert, status) xuống giao diện giám sát.
    """
    await ws_manager.connect(websocket)
    try:
        while True:
            # Duy trì kết nối, chỉ nhận gói ping/keepalive từ trình duyệt (không nhận lệnh điều khiển)
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)