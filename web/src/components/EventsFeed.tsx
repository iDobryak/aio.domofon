import React from "react";
import type { PanelEvent } from "../api/client";

export function EventsFeed({ events }: { events: PanelEvent[] }) {
  return (
    <div style={{ border: "1px solid #e5e5e5", borderRadius: 16, padding: 16 }}>
      <div style={{ fontSize: 16, fontWeight: 700, marginBottom: 10 }}>Events</div>

      <div style={{ maxHeight: 380, overflow: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
        {events.length === 0 ? (
          <div style={{ fontSize: 12, color: "#666" }}>No events yet</div>
        ) : (
          events.map((e, idx) => (
            <div key={`${e.ts}-${idx}`} style={{ border: "1px solid #efefef", borderRadius: 12, padding: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 10 }}>
                <div style={{ fontWeight: 700 }}>{e.type}</div>
                <div style={{ fontSize: 12, color: "#666" }}>{new Date(e.ts).toLocaleString()}</div>
              </div>
              <pre style={{ margin: "8px 0 0", fontSize: 12, whiteSpace: "pre-wrap" }}>
                {JSON.stringify(e.payload ?? {}, null, 2)}
              </pre>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
