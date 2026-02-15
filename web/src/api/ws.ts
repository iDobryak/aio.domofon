import { getToken } from "./auth";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

function toWsUrl(httpUrl: string): string {
  if (httpUrl.startsWith("https://")) return "wss://" + httpUrl.slice("https://".length);
  if (httpUrl.startsWith("http://")) return "ws://" + httpUrl.slice("http://".length);
  return httpUrl;
}

export type WsMessage =
  | { type: "state"; data: any }
  | { type: "event"; data: any }
  | { type: "command"; data: any };

export function connectPanelWs(panelId: string, onMessage: (msg: WsMessage) => void) {
  const wsBase = toWsUrl(API_BASE);
  const token = getToken();
  const qs = token ? `?token=${encodeURIComponent(token)}` : "";
  const ws = new WebSocket(`${wsBase}/ws/panels/${panelId}${qs}`);

  ws.onmessage = (ev) => {
    try {
      onMessage(JSON.parse(ev.data));
    } catch {}
  };

  return ws;
}
