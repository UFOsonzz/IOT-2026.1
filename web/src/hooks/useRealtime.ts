import { useEffect, useRef, useState } from "react";
import type { RealtimeEvent } from "../types";

const WS_URL = import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws/realtime";
const RECONNECT_DELAY_MS = 3000;
const PING_INTERVAL_MS = 20000;

interface RealtimeHandlers {
  onEvent: (event: RealtimeEvent) => void;
  /** Gọi khi kết nối lại sau gián đoạn, để tải bù sự kiện đã lỡ. */
  onReconnect: () => void;
}

/** Giữ một kết nối WebSocket trong suốt vòng đời component, tự kết nối lại khi rớt. */
export function useRealtime(handlers: RealtimeHandlers): boolean {
  const [connected, setConnected] = useState(false);
  const handlersRef = useRef(handlers);
  useEffect(() => {
    handlersRef.current = handlers;
  });

  useEffect(() => {
    let disposed = false;
    let wasConnected = false;
    let socket: WebSocket | undefined;
    let reconnectTimer: number | undefined;
    let pingTimer: number | undefined;

    const connect = () => {
      const ws = new WebSocket(WS_URL);
      socket = ws;
      ws.onopen = () => {
        if (disposed) return ws.close();
        setConnected(true);
        if (wasConnected) handlersRef.current.onReconnect();
        wasConnected = true;
        pingTimer = window.setInterval(() => ws.send("ping"), PING_INTERVAL_MS);
      };
      ws.onmessage = (message) => {
        if (disposed) return;
        try {
          handlersRef.current.onEvent(JSON.parse(message.data));
        } catch (err) {
          console.error("Lỗi phân tích gói tin WebSocket:", err);
        }
      };
      ws.onclose = () => {
        window.clearInterval(pingTimer);
        if (disposed) return;
        setConnected(false);
        reconnectTimer = window.setTimeout(connect, RECONNECT_DELAY_MS);
      };
      ws.onerror = () => ws.close();
    };

    connect();
    return () => {
      disposed = true;
      window.clearTimeout(reconnectTimer);
      window.clearInterval(pingTimer);
      if (socket?.readyState === WebSocket.OPEN) socket.close();
    };
  }, []);

  return connected;
}
