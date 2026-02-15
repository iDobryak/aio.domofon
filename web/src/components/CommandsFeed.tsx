import React from "react";
import type { PanelCommand } from "../api/client";

function statusStyle(status: PanelCommand["status"]) {
  const base = {
    display: "inline-block",
    padding: "2px 8px",
    borderRadius: 999,
    border: "1px solid #ddd",
    fontSize: 12,
    fontWeight: 700
  } as const;

  if (status === "OK") return { ...base, color: "#2e7d32", borderColor: "#2e7d32" };
  if (status === "TIMEOUT") return { ...base, color: "#b26a00", borderColor: "#b26a00" };
  if (status === "ERROR") return { ...base, color: "#b00020", borderColor: "#b00020" };
  return { ...base, color: "#444" };
}

export function CommandsFeed({ commands }: { commands: PanelCommand[] }) {
  return (
    <div style={{ border: "1px solid #e5e5e5", borderRadius: 16, padding: 16 }}>
      <div style={{ fontSize: 16, fontWeight: 700, marginBottom: 10 }}>Command log</div>

      <div style={{ maxHeight: 320, overflow: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
        {commands.length === 0 ? (
          <div style={{ fontSize: 12, color: "#666" }}>No commands yet</div>
        ) : (
          commands.map((c) => (
            <div key={c.correlation_id} style={{ border: "1px solid #efefef", borderRadius: 12, padding: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "center" }}>
                <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
                  <span style={statusStyle(c.status)}>{c.status}</span>
                  <span style={{ fontWeight: 800 }}>{c.cmd_type}</span>
                  <span style={{ fontSize: 12, color: "#666" }}>
                    {new Date(c.created_at).toLocaleString()}
                    {c.ack_at ? ` • ack ${new Date(c.ack_at).toLocaleString()}` : ""}
                  </span>
                </div>
                <span style={{ fontSize: 12, color: "#666" }}>{c.correlation_id}</span>
              </div>

              <details style={{ marginTop: 8 }}>
                <summary style={{ cursor: "pointer", fontSize: 12, color: "#333" }}>payload</summary>
                <pre style={{ margin: "8px 0 0", fontSize: 12, whiteSpace: "pre-wrap" }}>
                  {JSON.stringify({ req: c.req, ack: c.ack }, null, 2)}
                </pre>
              </details>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
