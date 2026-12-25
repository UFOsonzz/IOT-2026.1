import { RefreshCw, ShieldCheck } from "lucide-react";
import type { Device } from "../types";

interface Props {
  devices: Device[];
  deviceId: string;
  /** null: chưa có thông tin thiết bị từ Backend. */
  isOnline: boolean | null;
  verifying: boolean;
  onDeviceChange: (deviceId: string) => void;
  onVerify: () => void;
  onRefresh: () => void;
}

const FOCUS = "focus-visible:outline-white";

function connectionText(isOnline: boolean | null): string {
  if (isOnline === null) return "Chưa rõ trạng thái";
  return isOnline ? "Online" : "Offline";
}

function connectionDot(isOnline: boolean | null): string {
  if (isOnline === null) return "bg-shell-soft";
  return isOnline ? "bg-[#5fe0a0]" : "bg-[#ff9d92]";
}

export function AppHeader(props: Props) {
  const { devices, deviceId, isOnline, verifying } = props;
  const isListed = devices.some((device) => device.device_id === deviceId);

  return (
    <header className="bg-shell text-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 md:px-6">
        <h1 className="text-lg font-semibold">GSP Cold-Chain</h1>

        <div className="flex min-w-0 items-center gap-4">
          <select
            aria-label="Thiết bị"
            value={deviceId}
            onChange={(event) => props.onDeviceChange(event.target.value)}
            className={`min-w-0 rounded-md border border-white/25 bg-white/10 px-2.5 py-1.5 text-sm hover:bg-white/15 [&>option]:text-ink ${FOCUS}`}
          >
            {!isListed && <option value={deviceId}>{deviceId}</option>}
            {devices.map((device) => (
              <option key={device.device_id} value={device.device_id}>
                {device.device_name} ({device.device_id})
              </option>
            ))}
          </select>
          <span role="status" className="flex items-center gap-2 text-sm font-medium">
            <span className={`size-2.5 rounded-full ${connectionDot(isOnline)}`} />
            {connectionText(isOnline)}
          </span>
        </div>

        <div className="flex items-center gap-2 md:ml-auto">
          <button
            type="button"
            onClick={props.onVerify}
            disabled={verifying}
            className={`flex items-center gap-2 rounded-md bg-white px-3.5 py-2 text-sm font-semibold text-shell transition-colors hover:bg-ground disabled:opacity-60 ${FOCUS}`}
          >
            <ShieldCheck className="size-4" />
            {verifying ? "Đang kiểm toán..." : "Kiểm toán chuỗi chữ ký GSP"}
          </button>
          <button
            type="button"
            onClick={props.onRefresh}
            aria-label="Làm mới dữ liệu"
            title="Làm mới dữ liệu"
            className={`rounded-md border border-white/25 p-2 transition-colors hover:bg-white/15 ${FOCUS}`}
          >
            <RefreshCw className="size-4" />
          </button>
        </div>
      </div>
    </header>
  );
}
