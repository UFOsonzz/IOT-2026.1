import { useCallback, useEffect, useRef, useState } from "react";
import type {
  Device,
  RealtimeAlertPayload,
  RealtimeEvent,
  RealtimeTelemetryPayload,
  TelemetryRecord,
  VerifyChainSummary,
} from "./types";
import { AlertCenter } from "./components/AlertCenter";
import { AppHeader } from "./components/AppHeader";
import { AuditResult } from "./components/AuditResult";
import { CurrentReadings } from "./components/CurrentReadings";
import { HistoryFilters } from "./components/HistoryFilters";
import { TablePager } from "./components/TablePager";
import { TelemetryCharts } from "./components/TelemetryCharts";
import { TelemetryTable } from "./components/TelemetryTable";
import { useHistory } from "./hooks/useHistory";
import { useRealtime } from "./hooks/useRealtime";
import { LIVE_WINDOW_HOURS, useSequenceGaps } from "./hooks/useSequenceGaps";
import { fetchDevices, fetchTelemetry, fetchVerifyChain } from "./lib/api";
import { mergeRecords, withStatus } from "./lib/telemetry";
import { tempLevel, type TempLimits } from "./lib/status";
import { epochMillis, formatTimestamp, recordMillis } from "./lib/time";

const DEFAULT_DEVICE_ID = "GSP-TRUCK-01";
const DEFAULT_PAGE_SIZE = 100;
const DEFAULT_LIMITS: TempLimits = { min: 2, max: 8 };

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

/** Nói rõ trang đang xem phủ khoảng nào, vì một trang có thể ngắn hơn khoảng đã lọc. */
function describeRecords(records: TelemetryRecord[]): string {
  if (records.length === 0) return "Chưa có bản ghi để hiển thị";
  const newest = records[0];
  const oldest = records[records.length - 1];
  return `Đang xem ${records.length} bản ghi, từ ${formatTimestamp(oldest.ts_iso || oldest.ts_rtc)} đến ${formatTimestamp(newest.ts_iso || newest.ts_rtc)}`;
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

  // Số đo hiện tại luôn theo dữ liệu trực tiếp, kể cả khi bảng đang xem lịch sử.
  const latestRow: TelemetryRecord | undefined = liveRecords[0];
  const temp = latestRow?.temp_c ?? activeDevice?.temp_c ?? null;
  const hum = latestRow?.hum_pct ?? activeDevice?.hum_pct ?? null;
  const batteryReading = latestRow?.bat_v ?? activeDevice?.bat_v ?? null;
  const battery = batteryReading !== null && batteryReading > 0 ? batteryReading : null;
  const alertCode = latestRow?.alert_code ?? activeDevice?.alert_code ?? 0;
  const lastReadingAt = latestRow?.ts_iso ?? latestRow?.ts_rtc ?? activeDevice?.latest_ts_rtc;

  const limits: TempLimits = activeDevice
    ? { min: activeDevice.temp_min_c, max: activeDevice.temp_max_c }
    : DEFAULT_LIMITS;
  const level = tempLevel(temp, alertCode, limits);
  const isOnline = activeDevice?.is_online ?? false;
  const hasSensorFault = isOnline && activeDevice?.sensor_ok === false;
  // Mất kết nối hoặc mất cảm biến: số đang hiện là lần đo cuối, không phải hiện tại.
  const isStale = !isOnline || hasSensorFault;

  const hasRange = Boolean(history.range.from || history.range.to);
  const gapScope = history.isLive
    ? `${LIVE_WINDOW_HOURS} giờ qua`
    : hasRange
    ? "khoảng thời gian đang lọc"
    : "toàn bộ lịch sử";

  return (
    <div className="min-h-screen">
      <AppHeader
        devices={devices}
        deviceId={selectedDeviceId}
        isOnline={activeDevice ? isOnline : null}
        verifying={verifying}
        onDeviceChange={handleDeviceChange}
        onVerify={handleVerifyChain}
        onRefresh={loadLive}
      />

      <main className="mx-auto max-w-7xl space-y-4 px-4 py-5 md:px-6">
        <AlertCenter
          deviceId={selectedDeviceId}
          level={level}
          temp={temp}
          limits={limits}
          lastReadingAt={lastReadingAt}
          latestAlert={latestAlert}
          onDismissAlert={() => setLatestAlert(null)}
          offlineSince={isOnline ? null : activeDevice?.last_seen_at ?? null}
          sensorFault={hasSensorFault ? { since: activeDevice?.sensor_changed_at ?? null } : null}
          gaps={sequence.gaps}
          gapScope={gapScope}
          gapError={loadError ? null : sequence.error}
          loadError={loadError}
          isRealtimeLost={!wsConnected && !loadingLive}
        />

        {verifySummary && <AuditResult summary={verifySummary} onClose={() => setVerifySummary(null)} />}

        <CurrentReadings
          temp={temp}
          hum={hum}
          battery={battery}
          level={level}
          limits={limits}
          isStale={isStale}
          lastReadingAt={lastReadingAt}
          latestRecord={latestRow}
        />

        <section aria-labelledby="nhat-ky-do" className="overflow-hidden rounded-lg border border-line bg-panel">
          <div className="space-y-5 p-5 md:p-7">
            <div>
              <h2 id="nhat-ky-do" className="text-lg font-semibold">
                Nhật ký đo
              </h2>
              <p className="text-sm tabular-nums text-muted">{describeRecords(records)}</p>
            </div>
            <HistoryFilters
              deviceId={selectedDeviceId}
              range={history.range}
              isLive={history.isLive}
              onApply={history.applyRange}
              onLive={history.goLive}
            />
            {history.error && (
              <p role="alert" className="rounded-md bg-danger-soft px-4 py-3 text-sm text-danger">
                {history.error}
              </p>
            )}
            {records.length > 0 && (
              <div className={`transition-opacity ${loading ? "opacity-60" : ""}`}>
                <TelemetryCharts records={records} limits={limits} />
              </div>
            )}
          </div>

          <div className="border-t border-line">
            <TelemetryTable
              records={records}
              gaps={sequence.gaps?.items ?? []}
              loading={loading}
              limits={limits}
              emptyText={
                loadError
                  ? "Chưa tải được bản ghi."
                  : history.isLive
                  ? "Chưa có bản ghi nào. Bật thiết bị hoặc chạy Simulator để gửi dữ liệu."
                  : "Không có bản ghi trong khoảng thời gian đã chọn."
              }
            />
          </div>
          <TablePager
            pageNumber={history.pageNumber}
            pageSize={pageSize}
            canGoNewer={history.pageNumber > 1 && !loading}
            canGoOlder={olderCursor !== null && !loading}
            onNewer={history.goNewer}
            onOlder={() => olderCursor && history.goOlder(olderCursor)}
            onPageSizeChange={(size) => {
              // Con trỏ trang cũ không còn khớp với cỡ trang mới.
              history.applyRange(history.range);
              setPageSize(size);
            }}
          />
        </section>
      </main>
    </div>
  );
}
