export interface Device {
  device_id: string;
  device_name: string;
  storage_type: string;
  temp_min_c: number;
  temp_max_c: number;
  fw_version: string;
  is_online: boolean;
  last_seen_at: string | null;
  created_at: string;
  latest_seq_no: number | null;
  latest_ts_rtc: string | null;
  temp_c: number | null;
  hum_pct: number | null;
  bat_v: number | null;
  alert_code: number | null;
  is_backfill: boolean | null;
  sig_verified: boolean | null;
  sensor_ok: boolean;
  sensor_changed_at: string | null;
}

export interface TelemetryRecord {
  log_id?: number;
  device_id: string;
  seq_no: number;
  ts_rtc: string | number;
  ts_epoch?: number;
  ts_iso?: string;
  received_at?: string;
  is_backfill: boolean;
  temp_c: number;
  hum_pct: number;
  bat_v: number;
  alert_code: number;
  sha256_hash: string;
  ecdsa_sig: string;
  sig_verified: boolean;
}

export interface TelemetryPage {
  device_id: string;
  count: number;
  next_cursor: string | null;
  items: TelemetryRecord[];
}

/** Khoảng seq_no bị nhảy giữa hai bản ghi đã xác thực. */
export interface SequenceGap {
  first_seq: number;
  last_seq: number;
  missing_count: number;
  after_ts: string;
  before_ts: string;
  /** false: thẻ nhớ có thể còn đang đẩy bù. */
  is_settled: boolean;
}

export interface SequenceGaps {
  device_id: string;
  gap_count: number;
  missing_records: number;
  pending_records: number;
  items: SequenceGap[];
}

export interface VerifyChainSummary {
  device_id: string;
  total_records: number;
  valid_records: number;
  tampered_records: number;
  backfill_records: number;
  gap_count: number;
  missing_records: number;
  chain_intact: boolean;
  gsp_compliance_status: "VERIFIED" | "INCOMPLETE" | "COMPROMISED";
  first_record_at: string | null;
  last_record_at: string | null;
}

export interface RealtimeTelemetryPayload extends TelemetryRecord {
  ts_iso: string;
  computed_sha256: string;
}

export interface RealtimeStatusPayload {
  device_id: string;
  state: "ONLINE" | "OFFLINE";
  is_online: boolean;
  /** null: bản tin không mang trạng thái cảm biến. */
  sensor_ok: boolean | null;
  updated_at: string;
}

export interface RealtimeAlertPayload {
  alert_id: number | null;
  device_id: string;
  seq_no: number;
  alert_code: number;
  severity: string;
  temp_c: number;
  hum_pct: number;
  message: string;
  ts_rtc: number;
  ts_iso: string;
}

export type RealtimeEvent =
  | {
      event: "telemetry" | "sync";
      inserted: boolean;
      data: RealtimeTelemetryPayload;
    }
  | {
      event: "status";
      data: RealtimeStatusPayload;
    }
  | {
      event: "alert";
      data: RealtimeAlertPayload;
    };