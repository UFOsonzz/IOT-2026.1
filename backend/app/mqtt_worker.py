import asyncio
import json
import logging
import math
import os
from datetime import datetime, timezone
from typing import Any

import paho.mqtt.client as mqtt
import psycopg2

from app.alert_messages import VIOLATION_LABELS, is_late, tamper_message, violation_message
from app.db import (
    get_device_public_key,
    insert_alert,
    insert_audit_log,
    insert_telemetry,
    is_telemetry_stored,
    record_sensor_state,
    update_device_status,
)
from app.sensor_state import SensorNotice
from app.signature import SignatureStatus, build_canonical_string, compute_sha256_hex, verify_signature
from app.telegram_notifier import TelegramNotifier

logger = logging.getLogger("gsp.mqtt_worker")

MQTT_BROKER_HOST = os.getenv("MQTT_BROKER_HOST", "mosquitto")
MQTT_BROKER_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
MQTT_CLIENT_ID = "gsp_backend_worker"

SUBSCRIBED_TOPICS = [
    ("gsp/v1/+/telemetry", 1),
    ("gsp/v1/+/sync", 1),
    ("gsp/v1/+/alert", 1),
    ("gsp/v1/+/status", 1),
]


# Độ dài cột trong telemetry_logs: cắt bớt để gói tin giả vẫn lưu được làm bằng chứng.
SHA256_COLUMN_LENGTH = 64
SIGNATURE_COLUMN_LENGTH = 160

SENSOR_STATES = {"OK": True, "ERROR": False}


def parse_measurement(payload: dict[str, Any], field: str) -> float:
    """Đọc số đo làm tròn 2 chữ số; từ chối NaN/Infinity vì làm hỏng JSON trả về từ API."""
    value = float(payload[field])
    if not math.isfinite(value):
        raise ValueError(f"{field} không phải số hữu hạn: {value}")
    return round(value, 2)


class GSPMqttWorker:
    """
    Worker lắng nghe MQTT Broker với Persistent Session (clean_session=False, QoS=1).
    Xác thực chữ ký số, lưu vào TimescaleDB, đẩy sự kiện qua asyncio.Queue xuống WebSocket
    và chuyển sự cố cho TelegramNotifier.
    """

    def __init__(self, event_queue: asyncio.Queue, loop: asyncio.AbstractEventLoop, notifier: TelegramNotifier):
        self.event_queue = event_queue
        self.loop = loop
        self.notifier = notifier

        # Tương thích cả paho-mqtt 1.x và 2.x
        if hasattr(mqtt, "CallbackAPIVersion"):
            self.client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION1,
                client_id=MQTT_CLIENT_ID,
                clean_session=False,
            )
        else:
            self.client = mqtt.Client(
                client_id=MQTT_CLIENT_ID,
                clean_session=False,
            )

        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect

    def start(self) -> None:
        """Kết nối tới Mosquitto Broker và khởi chạy vòng lặp mạng trên luồng nền."""
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        logger.info(
            "Đang kết nối MQTT Broker tại %s:%d (client_id=%s, clean_session=False)...",
            MQTT_BROKER_HOST,
            MQTT_BROKER_PORT,
            MQTT_CLIENT_ID,
        )
        self.client.connect_async(MQTT_BROKER_HOST, MQTT_BROKER_PORT, keepalive=60)
        self.client.loop_start()

    def stop(self) -> None:
        """Dừng vòng lặp mạng và ngắt kết nối MQTT an toàn."""
        logger.info("Đang dừng GSPMqttWorker...")
        self.client.loop_stop()
        self.client.disconnect()

    def _enqueue_ws_event(self, event_data: dict[str, Any]) -> None:
        """Đẩy sự kiện JSON sang hàng đợi asyncio một cách an toàn giữa các luồng (Thread-safe)."""
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.event_queue.put_nowait, event_data)

    def _on_connect(self, client: mqtt.Client, userdata: Any, flags: dict, rc: int) -> None:
        if rc == 0:
            logger.info("Kết nối MQTT Broker thành công! Đang đăng ký các kênh GSP QoS 1...")
            client.subscribe(SUBSCRIBED_TOPICS)
        else:
            logger.error("Kết nối MQTT thất bại với mã lỗi rc=%d", rc)

    def _on_disconnect(self, client: mqtt.Client, userdata: Any, rc: int) -> None:
        if rc != 0:
            logger.warning("Mất kết nối đột ngột tới MQTT Broker (rc=%d). Đang tự động kết nối lại...", rc)

    def _on_message(self, client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
        topic = msg.topic
        parts = topic.split("/")
        if len(parts) != 4 or parts[0] != "gsp" or parts[1] != "v1":
            logger.warning("Bỏ qua topic không hợp lệ: %s", topic)
            return

        topic_device_id = parts[2]
        channel = parts[3]

        try:
            payload_str = msg.payload.decode("utf-8")
            payload = json.loads(payload_str)
        except Exception as exc:
            logger.error("Payload JSON không hợp lệ trên topic %s: %s", topic, exc)
            return

        try:
            if channel in ("telemetry", "sync"):
                self._handle_telemetry_or_sync(topic_device_id, channel, payload)
            elif channel == "status":
                self._handle_status(topic_device_id, payload)
            elif channel == "alert":
                self._handle_alert(topic_device_id, payload)
        except Exception as exc:
            logger.error("Lỗi xử lý bản tin trên kênh %s (thiết bị %s): %s", channel, topic_device_id, exc)

    def _handle_telemetry_or_sync(
        self,
        topic_device_id: str,
        channel: str,
        payload: dict[str, Any],
    ) -> None:
        device_id = str(payload.get("device_id", topic_device_id))
        seq_no = int(payload["seq_no"])
        ts_rtc = int(payload["ts_rtc"])
        temp_c = parse_measurement(payload, "temp_c")
        hum_pct = parse_measurement(payload, "hum_pct")
        bat_v = parse_measurement(payload, "bat_v")
        alert_code = int(payload.get("alert_code", 0))
        sha256_hash = str(payload.get("sha256_hash", ""))
        ecdsa_sig = str(payload.get("ecdsa_sig", ""))

        # 1. Tái tạo chuỗi chuẩn hóa (Canonical String) và băm SHA-256
        canonical_str = build_canonical_string(
            device_id=device_id,
            seq_no=seq_no,
            ts_rtc=ts_rtc,
            temp_c=temp_c,
            hum_pct=hum_pct,
            alert_code=alert_code,
        )
        computed_sha256 = compute_sha256_hex(canonical_str)

        # 2. Xác thực chữ ký ECDSA bằng public key đã đăng ký của thiết bị
        sig_status = verify_signature(
            canonical_str=canonical_str,
            received_hash=sha256_hash,
            signature_hex=ecdsa_sig,
            public_key_pem=get_device_public_key(device_id),
        )
        sig_verified = sig_status is SignatureStatus.VALID
        is_backfill = channel == "sync"

        record = {
            "device_id": device_id,
            "seq_no": seq_no,
            "ts_rtc": ts_rtc,
            "is_backfill": is_backfill,
            "temp_c": temp_c,
            "hum_pct": hum_pct,
            "bat_v": bat_v,
            "alert_code": alert_code,
            "sha256_hash": sha256_hash[:SHA256_COLUMN_LENGTH],
            "ecdsa_sig": ecdsa_sig[:SIGNATURE_COLUMN_LENGTH],
            "sig_verified": sig_verified,
        }

        # 3. Lưu vào Hypertable TimescaleDB (chống trùng lặp bằng ON CONFLICT DO NOTHING)
        inserted = insert_telemetry(record)

        if sig_status is SignatureStatus.KEY_NOT_REGISTERED:
            logger.warning(
                "Thiết bị %s chưa đăng ký public key; seq_no=%d bị đánh dấu không hợp lệ. "
                "Đăng ký bằng: python -m app.register_device_key %s",
                device_id,
                seq_no,
                device_id,
            )
        elif not sig_verified:
            logger.warning(
                "CẢNH BÁO GIẢ MẠO DỮ LIỆU! Lý do=%s, thiết bị=%s, seq_no=%d, hash_nhận=%s, hash_tính=%s",
                sig_status.value,
                device_id,
                seq_no,
                sha256_hash,
                computed_sha256,
            )

        # 4. Đẩy sự kiện xuống hàng đợi asyncio.Queue để phát qua WebSocket
        ws_event = {
            "event": "sync" if is_backfill else "telemetry",
            "inserted": inserted,
            "data": {
                **record,
                "ts_iso": datetime.fromtimestamp(ts_rtc, tz=timezone.utc).isoformat(),
                "computed_sha256": computed_sha256,
            },
        }
        self._enqueue_ws_event(ws_event)

        if sig_status in (SignatureStatus.HASH_MISMATCH, SignatureStatus.SIGNATURE_INVALID):
            self._report_tampering(record, sig_status, computed_sha256, inserted)

    def _report_tampering(
        self,
        record: dict[str, Any],
        sig_status: SignatureStatus,
        computed_sha256: str,
        inserted: bool,
    ) -> None:
        """Ghi audit_logs và báo Telegram; bỏ qua nếu chỉ là bản tin QoS 1 giao lặp."""
        if not inserted and is_telemetry_stored(record):
            return
        insert_audit_log(
            "TAMPER_DETECTED",
            record["device_id"],
            f"Goi tin #{record['seq_no']} khong vuot qua xac thuc: {sig_status.value}",
            {
                "reason": sig_status.value,
                "seq_no": record["seq_no"],
                "ts_rtc": datetime.fromtimestamp(record["ts_rtc"], tz=timezone.utc).isoformat(),
                "temp_c": record["temp_c"],
                "hum_pct": record["hum_pct"],
                "alert_code": record["alert_code"],
                "is_backfill": record["is_backfill"],
                "stored_in_telemetry_logs": inserted,
                "received_sha256": record["sha256_hash"],
                "computed_sha256": computed_sha256,
            },
        )
        self.notifier.notify((record["device_id"], "TAMPER"), tamper_message(record, sig_status))

    def _handle_status(self, topic_device_id: str, payload: dict[str, Any]) -> None:
        state_str = str(payload.get("state", "OFFLINE")).upper()
        is_online = state_str == "ONLINE"
        # Bản tin LWT và firmware cũ không có trường sensor: giữ nguyên trạng thái đã biết.
        sensor_ok = SENSOR_STATES.get(str(payload.get("sensor", "")).upper())
        now = datetime.now(timezone.utc)
        update_device_status(topic_device_id, is_online)

        ws_event = {
            "event": "status",
            "data": {
                "device_id": topic_device_id,
                "state": state_str,
                "is_online": is_online,
                "sensor_ok": sensor_ok,
                "updated_at": now.isoformat(),
            },
        }
        self._enqueue_ws_event(ws_event)
        if sensor_ok is not None:
            self._report_sensor_state(SensorNotice(topic_device_id, sensor_ok, int(now.timestamp())))

    def _report_sensor_state(self, notice: SensorNotice) -> None:
        try:
            is_new = record_sensor_state(notice.device_id, notice.sensor_ok)
        except psycopg2.OperationalError as exc:
            # CSDL ngừng hoạt động không được làm mất cảnh báo hỏng cảm biến.
            logger.error("Không ghi được trạng thái cảm biến của thiết bị %s: %s", notice.device_id, exc)
            is_new = not notice.sensor_ok
        if is_new:
            logger.warning("Cảm biến của thiết bị %s: %s", notice.device_id, "OK" if notice.sensor_ok else "MẤT TÍN HIỆU")
            self.notifier.notify_sensor(notice)

    def _handle_alert(self, topic_device_id: str, payload: dict[str, Any]) -> None:
        device_id = str(payload.get("device_id", topic_device_id))
        ts_rtc = int(payload.get("ts_rtc", int(datetime.now(timezone.utc).timestamp())))
        alert_code = int(payload.get("alert_code", 1))
        if alert_code not in VIOLATION_LABELS:
            # Mỗi mã có cooldown riêng, nên mã lạ sẽ giúp kẻ tấn công gửi tràn Telegram.
            raise ValueError(f"alert_code không hợp lệ: {alert_code}")
        alert_record = {
            "device_id": device_id,
            "seq_no": int(payload.get("seq_no", 0)),
            "alert_code": alert_code,
            "severity": str(payload.get("severity", "CRITICAL")),
            "temp_c": parse_measurement(payload, "temp_c"),
            "hum_pct": parse_measurement(payload, "hum_pct"),
            "message": str(payload.get("message", "Cảnh báo vượt ngưỡng nhiệt độ GSP!")),
            "ts_rtc": ts_rtc,
        }
        try:
            alert_id = insert_alert(alert_record)
            is_new = alert_id is not None
        except psycopg2.OperationalError as exc:
            # CSDL ngừng hoạt động không được làm mất cảnh báo quá nhiệt.
            logger.error("Không lưu được cảnh báo của thiết bị %s: %s", device_id, exc)
            alert_id, is_new = None, True

        if is_new:
            if is_late(ts_rtc, datetime.now(timezone.utc)):
                self.notifier.notify_late_violation(alert_record)
            else:
                self.notifier.notify((device_id, "VIOLATION", alert_code), violation_message(alert_record))

        ws_event = {
            "event": "alert",
            "data": {
                **alert_record,
                "alert_id": alert_id,
                "ts_iso": datetime.fromtimestamp(ts_rtc, tz=timezone.utc).isoformat(),
            },
        }
        self._enqueue_ws_event(ws_event)
