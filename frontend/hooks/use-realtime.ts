"use client";
import { useEffect, useState } from "react";
import { api } from "../lib/api";

type State = "connecting" | "connected" | "disconnected";
type EventMessage = {
  event: string;
  version: number;
  timestamp: string;
  data: Record<string, unknown>;
};
export function useRealtime(enabled: boolean) {
  const [status, setStatus] = useState<State>("disconnected");
  const [latest, setLatest] = useState<EventMessage | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let ping: ReturnType<typeof setInterval> | undefined;
    let stopped = false;
    let attempt = 0;
    let lastEvent = 0;
    const connect = () => {
      if (stopped) return;
      setStatus("connecting");
      const scheme = location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(`${scheme}//${location.host}/ws/v1/realtime`);
      socket.onopen = () => {
        attempt = 0;
        lastEvent = Date.now();
        setStatus("connected");
        ping = setInterval(() => {
          if (socket?.readyState === WebSocket.OPEN) {
            if (Date.now() - lastEvent > 45_000) socket.close();
            else
              socket.send(
                JSON.stringify({ event: "system.ping", version: 1, data: {} }),
              );
          }
        }, 15_000);
      };
      socket.onmessage = (message) => {
        try {
          const event = JSON.parse(message.data) as EventMessage;
          if (!event.event || event.version !== 1) return;
          lastEvent = Date.now();
          setLatest(event);
        } catch {
          /* Ignore malformed server frames; never render unvalidated values. */
        }
      };
      socket.onclose = (event) => {
        if (ping) clearInterval(ping);
        setStatus("disconnected");
        if (stopped || event.code === 4403 || event.code === 4429) return;
        if (event.code === 4401) {
          void api("/auth/me")
            .then(() => {
              if (!stopped) connect();
            })
            .catch(() => undefined);
          return;
        }
        const base = Math.min(30_000, 500 * 2 ** Math.min(attempt++, 6));
        timer = setTimeout(connect, base * (0.75 + Math.random() * 0.5));
      };
      socket.onerror = () => socket?.close();
    };
    connect();
    return () => {
      stopped = true;
      if (timer) clearTimeout(timer);
      if (ping) clearInterval(ping);
      socket?.close();
    };
  }, [enabled]);
  return { status, latest };
}
