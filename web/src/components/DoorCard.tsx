import React from "react";
import type { PanelState } from "../api/client";

const STALE_SEC = 12;

function badgeStyle() {
  return {
    display: "inline-block",
    padding: "4px 10px",
    borderRadius: 999,
    border: "1px solid #ddd",
    fontSize: 12
  } as const;
}

export function DoorCard(props: {
  panelId: string;
  state: PanelState | null;
  onUnlock: (ms: number) => void;
  busy: boolean;
  error: string | null;
}) {
  const { panelId, state, onUnlock, busy, error } = props;

  const ts = state ? Date.parse(state.ts) : 0;
  const ageSec = state ? Math.max(0, (Date.now() - ts) / 1000) : Infinity;
  const effectiveOnline = !!state && ageSec <= STALE_SEC;

  return (
    <div style={{ border: "1px solid #e5e5e5", borderRadius: 16, padding: 16, boxShadow: "0 1px 8px rgba(0,0,0,0.04)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "baseline" }}>
        <div>
          <div style={{ fontSize: 18, fontWeight: 700 }}>Panel: {panelId}</div>
          <div style={{ fontSize: 12, color: "#666" }}>
            {state ? `Updated: ${new Date(state.ts).toLocaleString()} • age ${Math.round(ageSec)}s` : "No state yet"}
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", justifyContent: "flex-end" }}>
          <span
            style={{
              ...badgeStyle(),
              borderColor: effectiveOnline ? "#2e7d32" : "#b00020",
              color: effectiveOnline ? "#2e7d32" : "#b00020",
              fontWeight: 700
            }}
          >
            {effectiveOnline ? "ONLINE" : "OFFLINE"}
          </span>
          <span style={badgeStyle()}>door: {state?.door_state ?? "UNKNOWN"}</span>
          <span style={badgeStyle()}>lock: {state?.lock_state ?? "UNKNOWN"}</span>
          <span style={badgeStyle()}>fw: {state?.fw ?? "-"}</span>
        </div>
      </div>

      <div style={{ marginTop: 14, display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        <button
          disabled={busy || !effectiveOnline}
          onClick={() => onUnlock(1200)}
          style={{
            padding: "10px 14px",
            borderRadius: 12,
            border: "1px solid #ddd",
            background: busy ? "#f6f6f6" : "white",
            cursor: busy ? "not-allowed" : "pointer",
            fontWeight: 600
          }}
        >
          Unlock (1.2s)
        </button>

        <button
          disabled={busy || !effectiveOnline}
          onClick={() => onUnlock(3000)}
          style={{
            padding: "10px 14px",
            borderRadius: 12,
            border: "1px solid #ddd",
            background: busy ? "#f6f6f6" : "white",
            cursor: busy ? "not-allowed" : "pointer",
            fontWeight: 600
          }}
        >
          Unlock (3s)
        </button>

        {error ? (
          <span style={{ fontSize: 12, color: "#b00020" }}>{error}</span>
        ) : !effectiveOnline ? (
          <span style={{ fontSize: 12, color: "#b00020" }}>
            State stale &gt; {STALE_SEC}s — считаем панель офлайн, команды блокируем.
          </span>
        ) : (
          <span style={{ fontSize: 12, color: "#666" }}>Backend → MQTT → panel-agent → ack</span>
        )}
      </div>
    </div>
  );
}
