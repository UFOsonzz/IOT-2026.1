import { useCallback, useEffect, useRef, useState } from "react";
import {
  Thermometer,
  Droplets,
  BatteryCharging,
  ShieldCheck,
  ShieldAlert,
  Unplug,
  Wifi,
  WifiOff,
  AlertTriangle,
  RefreshCw,
  Database,
  CheckCircle2,
  XCircle,
  Lock,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import type {
  Device,
  RealtimeAlertPayload,
  RealtimeEvent,
  RealtimeTelemetryPayload,
  TelemetryRecord,
  VerifyChainSummary,
} from "./types";
import { GapNotice } from "./components/GapNotice";
import { HistoryFilters } from "./components/HistoryFilters";
import { SensorFaultBanner } from "./components/SensorFaultBanner";
import { TelemetryCharts } from "./components/TelemetryCharts";
import { TelemetryTable } from "./components/TelemetryTable";
import { useHistory } from "./hooks/useHistory";
import { useRealtime } from "./hooks/useRealtime";
import { LIVE_WINDOW_HOURS, useSequenceGaps } from "./hooks/useSequenceGaps";
import { fetchDevices, fetchTelemetry, fetchVerifyChain } from "./lib/api";
import { mergeRecords, withStatus } from "./lib/telemetry";
import { tempLevel } from "./lib/status";
import { epochMillis, formatTimestamp, recordMillis } from "./lib/time";

const DEFAULT_DEVICE_ID = "GSP-TRUCK-01";
const DEFAULT_PAGE_SIZE = 100;
const PAGER_BUTTON =
  "flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 " +
  "text-slate-200 font-semibold cursor-pointer disabled:opacity-40 disabled:cursor-default";

function withLatestReading(device: Device, record: RealtimeTelemetryPayload): Device {
  if (device.device_id !== record.device_id || recordMillis(record) <= epochMillis(device.latest_ts_rtc)) {
    return device;
  }
  return {
    ...device,
    is_online: true,
    last_seen_at: record.ts_iso,
    latest_seq_no: record.seq_no,
    latest_ts_rtc: record.ts_iso,
    temp_c: record.temp_c,
    hum_pct: record.hum_pct,
    bat_v: record.bat_v,
    alert_code: record.alert_code,
    is_backfill: record.is_backfill,
    sig_verified: record.sig_verified,
  };
}

export default function App() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>(
    () => new URLSearchParams(window.location.search).get("device") || DEFAULT_DEVICE_ID
  );
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);
  const [liveRecords, setLiveRecords] = useState<TelemetryRecord[]>([]);
  const [loadingLive, setLoadingLive] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [verifySummary, setVerifySummary] = useState<VerifyChainSummary | null>(null);
  const [verifying, setVerifying] = useState<boolean>(false);
  const [latestAlert, setLatestAlert] = useState<RealtimeAlertPayload | null>(null);
  const history = useHistory(selectedDeviceId, pageSize);
  const sequence = useSequenceGaps(selectedDeviceId, history.range, history.isLive);
  const loadRef = useRef<AbortController | null>(null);

  const loadLive = useCallback(async () => {
    loadRef.current?.abort();
    const controller = new AbortController();
    loadRef.current = controller;
    setLoadingLive(true);
    try {
      const [deviceList, page] = await Promise.all([
        fetchDevices(),
        fetchTelemetry(selectedDeviceId, { limit: pageSize, signal: controller.signal }),
      ]);
      if (controller.signal.aborted) return;
      setDevices(deviceList);
      // Gộp thay vì ghi đè: bản ghi có thể đã đến qua WebSocket trong lúc chờ API.
      setLiveRecords((prev) => mergeRecords(page.items, prev, pageSize));
      setLoadError(null);
    } catch (err) {
      if (!controller.signal.aborted) setLoadError((err as Error).message);
    } finally {
      if (!controller.signal.aborted) setLoadingLive(false);
    }
  }, [selectedDeviceId, pageSize]);

  useEffect(() => {
    loadLive();
    return () => loadRef.current?.abort();
  }, [loadLive]);

  const handleRealtimeEvent = (payload: RealtimeEvent) => {
    if (payload.event === "telemetry" || payload.event === "sync") {
      if (!payload.inserted) return;
      const record = payload.data;
      setDevices((prev) => prev.map((device) => withLatestReading(device, record)));
      if (record.device_id === selectedDeviceId) {
        setLiveRecords((prev) => mergeRecords([{ ...record, ts_rtc: record.ts_iso }], prev, pageSize));
      }
    } else if (payload.event === "status") {
      const status = payload.data;
      setDevices((prev) => prev.map((device) => withStatus(device, status)));
    } else if (payload.event === "alert") {
      setLatestAlert(payload.data);
    }
  };
  const wsConnected = useRealtime({ onEvent: handleRealtimeEvent, onReconnect: loadLive });

  const handleDeviceChange = (deviceId: string) => {
    setSelectedDeviceId(deviceId);
    setLiveRecords([]);
    setVerifySummary(null);
    history.applyRange(history.range);
    window.history.replaceState(null, "", `?device=${encodeURIComponent(deviceId)}`);
  };

  const handleVerifyChain = async () => {
    setVerifying(true);
    try {
      setVerifySummary(await fetchVerifyChain(selectedDeviceId));
      setLoadError(null);
    } catch (err) {
      setLoadError((err as Error).message);
    } finally {
      setVerifying(false);
    }
  };

  // Trang lịch sử đầu tiên chưa tải xong: giữ dữ liệu trực tiếp (làm mờ) thay vì chớp bảng rỗng.
  const awaitingFirstPage = !history.isLive && !history.page && !history.error;
  const records =
    history.isLive || awaitingFirstPage ? liveRecords : history.page?.items ?? [];
  const loading = history.isLive ? loadingLive : history.loading || awaitingFirstPage;
  const lastLiveRecord = liveRecords[liveRecords.length - 1];
  const olderCursor = history.isLive
    ? liveRecords.length === pageSize
      ? String(lastLiveRecord.ts_rtc)
      : null
    : history.page?.next_cursor ?? null;

  const activeDevice: Device | undefined = devices.find((d) => d.device_id === selectedDeviceId);

  // Thẻ chỉ số luôn theo dữ liệu trực tiếp, kể cả khi bảng đang xem lịch sử.
  const latestRow: TelemetryRecord | undefined = liveRecords[0];

  const currentTemp =
    latestRow?.temp_c ?? activeDevice?.temp_c ?? null;
  const currentHum =
    latestRow?.hum_pct ?? activeDevice?.hum_pct ?? null;
  const batteryReading = latestRow?.bat_v ?? activeDevice?.bat_v ?? null;
  const currentBat = batteryReading !== null && batteryReading > 0 ? batteryReading : null;
  const currentAlertCode =
    latestRow?.alert_code ?? activeDevice?.alert_code ?? 0;
  const hasRange = Boolean(history.range.from || history.range.to);
  const gapScope = history.isLive
    ? `${LIVE_WINDOW_HOURS} giờ qua`
    : hasRange
    ? "khoảng thời gian đang lọc"
    : "toàn bộ lịch sử";
  const isOnline = activeDevice?.is_online ?? false;
  const sensorFault = isOnline && activeDevice?.sensor_ok === false;

  const minTempLimit = activeDevice?.temp_min_c ?? 2.0;
  const maxTempLimit = activeDevice?.temp_max_c ?? 8.0;

  const level = tempLevel(currentTemp, currentAlertCode, { min: minTempLimit, max: maxTempLimit });
  const isTempViolation = level === "high" || level === "low";
  // Mất kết nối hoặc mất cảm biến: số đang hiện là lần đo cuối, không phải hiện tại.
  const isStale = !isOnline || sensorFault;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-4 md:p-6">
      {/* Header */}
      <header className="max-w-7xl mx-auto flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-2 text-cyan-400 text-xs font-semibold uppercase tracking-wider">
            <Lock className="w-4 h-4" />
            <span>Unidirectional & Append-Only GSP Architecture</span>
          </div>
          <h1 className="text-2xl md:text-3xl font-bold text-white mt-1">
            GSP Cold-Chain IoT Monitor
          </h1>
          <p className="text-slate-400 text-sm mt-0.5">
            Thiết bị: {activeDevice?.device_name || "—"}{" "}
            ({selectedDeviceId}) • Ngưỡng chuẩn: +{minTempLimit.toFixed(1)}°C
            đến +{maxTempLimit.toFixed(1)}°C
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Trạng thái Thiết bị (MQTT LWT / Status) */}
          <div
            className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-bold border ${
              isOnline
                ? "bg-emerald-950/60 border-emerald-600 text-emerald-300"
                : "bg-rose-950/60 border-rose-600 text-rose-300"
            }`}
          >
            {isOnline ? (
              <Wifi className="w-4 h-4 text-emerald-400" />
            ) : (
              <WifiOff className="w-4 h-4 text-rose-400" />
            )}
            <span>THIẾT BỊ: {isOnline ? "ONLINE" : "OFFLINE (LWT)"}</span>
          </div>

          {sensorFault && (
            <div className="flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-bold border bg-orange-950/60 border-orange-500 text-orange-200">
              <Unplug className="w-4 h-4 text-orange-400" />
              <span>CẢM BIẾN: MẤT TÍN HIỆU</span>
            </div>
          )}

          {/* Trạng thái kênh WebSocket */}
          <div
            className={`flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium border ${
              wsConnected
                ? "bg-slate-900 border-slate-700 text-cyan-300"
                : "bg-amber-950/50 border-amber-700 text-amber-300"
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                wsConnected ? "bg-cyan-400 animate-ping" : "bg-amber-400"
              }`}
            />
            <span>{wsConnected ? "WS Realtime Connected" : "WS Reconnecting..."}</span>
          </div>

          {/* Nút Kiểm toán chuỗi chữ ký GSP */}
          <button
            onClick={handleVerifyChain}
            disabled={verifying}
            className="flex items-center gap-2 bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white font-semibold text-xs px-4 py-2.5 rounded-lg shadow transition cursor-pointer"
          >
            <ShieldCheck className="w-4 h-4" />
            <span>
              {verifying
                ? "Đang kiểm toán..."
                : "Kiểm toán chuỗi chữ ký GSP"}
            </span>
          </button>

          <button
            onClick={loadLive}
            className="p-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300 transition cursor-pointer"
            title="Làm mới dữ liệu"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </header>

      <main className="max-w-7xl mx-auto mt-6 space-y-6">
        {loadError && (
          <p role="alert" className="rounded-xl border border-rose-700 bg-rose-950/50 px-4 py-3 text-sm text-rose-200">
            {loadError}
          </p>
        )}

        {sensorFault && (
          <SensorFaultBanner
            since={activeDevice?.sensor_changed_at ?? null}
            lastReadingAt={latestRow?.ts_iso ?? latestRow?.ts_rtc ?? activeDevice?.latest_ts_rtc}
          />
        )}

        <GapNotice
          gaps={sequence.gaps}
          error={sequence.error}
          scope={gapScope}
        />

        {/* Banner cảnh báo khẩn cấp nếu vượt ngưỡng */}
        {(isTempViolation || latestAlert) && (
          <div className="bg-red-950/90 border-2 border-red-500 rounded-xl p-4 flex items-center justify-between animate-pulse">
            <div className="flex items-center gap-3">
              <AlertTriangle className="w-7 h-7 text-red-400 shrink-0" />
              <div>
                <h2 className="text-red-200 font-bold text-sm md:text-base">
                  CẢNH BÁO VI PHẠM NGƯỠNG VI KHÍ HẬU GSP (ALERT CODE:{" "}
                  {latestAlert?.alert_code ?? currentAlertCode})
                </h2>
                <p className="text-red-300 text-xs md:text-sm">
                  {latestAlert
                    ? `${latestAlert.device_id}: ${latestAlert.message} (Nhiệt độ: ${latestAlert.temp_c.toFixed(
                        2
                      )}°C lúc ${formatTimestamp(latestAlert.ts_iso)})`
                    : `Nhiệt độ hiện tại (${currentTemp?.toFixed(
                        2
                      )}°C) nằm ngoài dải bảo quản an toàn [+${minTempLimit.toFixed(
                        1
                      )}°C .. +${maxTempLimit.toFixed(1)}°C]!`}
                </p>
              </div>
            </div>
            {latestAlert && (
              <button
                onClick={() => setLatestAlert(null)}
                className="text-xs px-3 py-1 rounded bg-red-900 hover:bg-red-800 text-red-100 border border-red-600"
              >
                Đã xem
              </button>
            )}
          </div>
        )}

        {/* 4 Thẻ chỉ số chính (KPI Cards) */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* Thẻ Nhiệt độ - Đổi sang Đỏ nhấp nháy khi vi phạm */}
          <div
            className={`rounded-xl p-5 border transition ${
              isTempViolation
                ? "bg-red-950/80 border-red-500 animate-pulse shadow-lg shadow-red-950/50"
                : "bg-slate-900/90 border-slate-800"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Nhiệt độ Kho / Thùng xe
              </span>
              <Thermometer
                className={`w-5 h-5 ${
                  isTempViolation ? "text-red-400" : "text-cyan-400"
                }`}
              />
            </div>
            <div className="mt-3 flex items-baseline gap-2">
              <span
                className={`text-3xl font-extrabold ${
                  isTempViolation ? "text-red-300" : "text-white"
                }`}
              >
                {currentTemp !== null ? `${currentTemp.toFixed(2)}°C` : "—"}
              </span>
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded ${
                  level === "none"
                    ? "bg-slate-500/20 text-slate-300"
                    : isStale
                    ? "bg-orange-500/30 text-orange-200"
                    : isTempViolation
                    ? "bg-red-500/30 text-red-200"
                    : "bg-emerald-500/20 text-emerald-300"
                }`}
              >
                {level === "none"
                  ? "CHƯA CÓ SỐ ĐO"
                  : isStale
                  ? "SỐ ĐO CŨ"
                  : isTempViolation
                  ? "VƯỢT NGƯỠNG"
                  : "ĐẠT CHUẨN GSP"}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-2">
              Ngưỡng cho phép: +{minTempLimit.toFixed(2)}°C → +
              {maxTempLimit.toFixed(2)}°C
            </p>
          </div>

          {/* Thẻ Độ ẩm */}
          <div className="rounded-xl p-5 bg-slate-900/90 border border-slate-800">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Độ ẩm Tương đối (SHT30)
              </span>
              <Droplets className="w-5 h-5 text-sky-400" />
            </div>
            <div className="mt-3 flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-white">
                {currentHum !== null ? `${currentHum.toFixed(2)}%` : "—"}
              </span>
              <span
                className={`text-xs px-2 py-0.5 rounded ${
                  isStale ? "font-semibold text-orange-200 bg-orange-500/30" : "text-sky-300 bg-sky-500/15"
                }`}
              >
                {currentHum === null ? "CHƯA CÓ SỐ ĐO" : isStale ? "SỐ ĐO CŨ" : "±2.0% RH"}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-2">
              Cảm biến I2C0 (0x44) • Chu kỳ đọc realtime
            </p>
          </div>

          {/* Thẻ Điện áp Pin 18650 */}
          <div className="rounded-xl p-5 bg-slate-900/90 border border-slate-800">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Nguồn Pin Dự phòng 18650
              </span>
              <BatteryCharging className="w-5 h-5 text-emerald-400" />
            </div>
            <div className="mt-3 flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-white">
                {currentBat !== null ? `${currentBat.toFixed(2)} V` : "—"}
              </span>
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded ${
                  currentBat !== null && currentBat < 3.5
                    ? "bg-amber-500/20 text-amber-300"
                    : "bg-emerald-500/20 text-emerald-300"
                }`}
              >
                {currentBat === null ? "CHƯA ĐO PIN" : currentBat < 3.5 ? "PIN YẾU" : "ỔN ĐỊNH"}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-2">
              ADC1 (GPIO34) • Chỉ hiển thị khi đã nối mạch đo pin
            </p>
          </div>

          {/* Thẻ Trạng thái Chữ ký số ECDSA bản tin mới nhất */}
          <div className="rounded-xl p-5 bg-slate-900/90 border border-slate-800">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                SHA-256 + Chữ ký ECDSA
              </span>
              {latestRow?.sig_verified === false ? (
                <ShieldAlert className="w-5 h-5 text-rose-400" />
              ) : (
                <ShieldCheck className="w-5 h-5 text-emerald-400" />
              )}
            </div>
            <div className="mt-3 flex items-center gap-2">
              {latestRow ? (
                latestRow.sig_verified ? (
                  <span className="inline-flex items-center gap-1.5 text-sm font-bold text-emerald-300 bg-emerald-950 border border-emerald-600 px-3 py-1 rounded-lg">
                    <CheckCircle2 className="w-4 h-4" />
                    SIGNATURE VERIFIED
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-sm font-bold text-rose-200 bg-rose-950 border border-rose-500 px-3 py-1 rounded-lg animate-bounce">
                    <XCircle className="w-4 h-4" />
                    TAMPERED
                  </span>
                )
              ) : (
                <span className="text-slate-500 text-sm">Chưa có bản ghi</span>
              )}
            </div>
            <p className="text-xs text-slate-400 mt-2 font-mono truncate">
              Seq #{latestRow?.seq_no ?? "—"} • ECDSA secp256r1 (P-256)
            </p>
          </div>
        </section>

        {/* Kết quả Kiểm toán chuỗi chữ ký GSP (Hiển thị khi bấm nút) */}
        {verifySummary && (
          <section
            className={`rounded-xl p-5 border ${
              verifySummary.chain_intact
                ? "bg-emerald-950/30 border-emerald-700"
                : "bg-rose-950/40 border-rose-600"
            }`}
          >
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
              <div className="flex items-start gap-3">
                {verifySummary.chain_intact ? (
                  <ShieldCheck className="w-7 h-7 text-emerald-400 shrink-0 mt-0.5" />
                ) : (
                  <ShieldAlert className="w-7 h-7 text-rose-400 shrink-0 mt-0.5" />
                )}
                <div>
                  <h3 className="text-base font-bold text-white">
                    Kết quả Kiểm toán Chuỗi Chữ ký Số GSP:{" "}
                    <span
                      className={
                        verifySummary.chain_intact
                          ? "text-emerald-400"
                          : "text-rose-400"
                      }
                    >
                      {verifySummary.gsp_compliance_status}
                    </span>
                  </h3>
                  <p className="text-xs text-slate-300 mt-1">
                    Thiết bị <strong>{verifySummary.device_id}</strong> • Từ:{" "}
                    {formatTimestamp(verifySummary.first_record_at)} đến{" "}
                    {formatTimestamp(verifySummary.last_record_at)}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-center">
                <div className="bg-slate-900/90 px-3 py-2 rounded-lg border border-slate-800">
                  <div className="text-xs text-slate-400">Tổng bản ghi</div>
                  <div className="text-lg font-bold text-white">
                    {verifySummary.total_records}
                  </div>
                </div>
                <div className="bg-slate-900/90 px-3 py-2 rounded-lg border border-emerald-800/60">
                  <div className="text-xs text-emerald-400">Hợp lệ (Verified)</div>
                  <div className="text-lg font-bold text-emerald-300">
                    {verifySummary.valid_records}
                  </div>
                </div>
                <div className="bg-slate-900/90 px-3 py-2 rounded-lg border border-rose-800/60">
                  <div className="text-xs text-rose-400">Giả mạo (Tampered)</div>
                  <div className="text-lg font-bold text-rose-300">
                    {verifySummary.tampered_records}
                  </div>
                </div>
                <div className="bg-slate-900/90 px-3 py-2 rounded-lg border border-rose-800/60">
                  <div className="text-xs text-rose-400">Bị thiếu (nhảy số)</div>
                  <div className="text-lg font-bold text-rose-300">
                    {verifySummary.missing_records}
                  </div>
                </div>
                <div className="bg-slate-900/90 px-3 py-2 rounded-lg border border-amber-800/60">
                  <div className="text-xs text-amber-400">Đẩy bù SD (Sync)</div>
                  <div className="text-lg font-bold text-amber-300">
                    {verifySummary.backfill_records}
                  </div>
                </div>
              </div>
            </div>
          </section>
        )}

        <HistoryFilters
          devices={devices}
          deviceId={selectedDeviceId}
          range={history.range}
          isLive={history.isLive}
          pageSize={pageSize}
          onDeviceChange={handleDeviceChange}
          onApply={history.applyRange}
          onLive={history.goLive}
          onPageSizeChange={(size) => {
            // Con trỏ trang cũ không còn khớp với cỡ trang mới.
            history.applyRange(history.range);
            setPageSize(size);
          }}
        />

        <div className={`transition-opacity ${loading ? "opacity-60" : ""}`}>
          <TelemetryCharts records={records} tempMin={minTempLimit} tempMax={maxTempLimit} />
        </div>

        {/* Bảng Lịch sử Bản ghi Bất biến */}
        <section className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div className="flex items-center gap-2">
              <Database className="w-5 h-5 text-cyan-400" />
              <h2 className="text-base font-bold text-white">
                Nhật ký Đo
              </h2>
            </div>
            <span className="text-xs text-slate-400">
              {history.isLive ? "Trực tiếp" : "Lịch sử"} • {records.length} bản ghi • UPDATE và DELETE bị khóa
            </span>
          </div>

          {history.error && (
            <p role="alert" className="px-5 py-3 text-sm text-rose-300 bg-rose-950/40">
              {history.error}
            </p>
          )}
          <TelemetryTable
            records={records}
            gaps={sequence.gaps?.items ?? []}
            loading={loading}
            tempMin={minTempLimit}
            tempMax={maxTempLimit}
            emptyText={
              history.isLive
                ? "Chưa có bản ghi nào. Hãy chạy Dummy Simulator hoặc bật mạch ESP32-S3 để đẩy dữ liệu!"
                : "Không có bản ghi trong khoảng thời gian đã chọn."
            }
          />

          <nav
            aria-label="Phân trang"
            className="px-5 py-3 border-t border-slate-800 flex items-center justify-end gap-3 text-xs text-slate-400"
          >
            <span>Trang {history.pageNumber}</span>
            <button
              onClick={history.goNewer}
              disabled={history.pageNumber === 1 || loading}
              className={PAGER_BUTTON}
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              Mới hơn
            </button>
            <button
              onClick={() => olderCursor && history.goOlder(olderCursor)}
              disabled={!olderCursor || loading}
              className={PAGER_BUTTON}
            >
              Cũ hơn
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </nav>
        </section>
      </main>
    </div>
  );
}
