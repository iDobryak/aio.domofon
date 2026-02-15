import { getToken } from "./auth";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

export type PanelState = {
  ts: string;
  door_state: "OPEN" | "CLOSED" | "UNKNOWN";
  lock_state: "LOCKED" | "UNLOCKED" | "UNKNOWN";
  online: boolean;
  fw: string;
};

export type PanelEvent = {
  ts: string;
  type: string;
  payload: Record<string, unknown>;
};

export type PanelCommand = {
  correlation_id: string;
  cmd_type: string;
  status: "SENT" | "OK" | "TIMEOUT" | "ERROR";
  created_at: string;
  ack_at: string | null;
  req: Record<string, unknown>;
  ack: Record<string, unknown> | null;
};

function authHeaders(extra?: Record<string,string>) {
  const t = getToken();
  return {
    ...(extra || {}),
    ...(t ? { "Authorization": `Bearer ${t}` } : {})
  };
}

export async function login(username: string, password: string): Promise<{access_token: string}> {
  const r = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password })
  });
  if (!r.ok) throw new Error(`login failed: ${r.status}`);
  return await r.json();
}

export async function getState(panelId: string): Promise<PanelState> {
  const r = await fetch(`${API_BASE}/api/panels/${panelId}/state`, { headers: authHeaders() });
  if (!r.ok) throw new Error(`getState failed: ${r.status}`);
  return await r.json();
}

export async function getEvents(panelId: string, limit = 50): Promise<PanelEvent[]> {
  const r = await fetch(`${API_BASE}/api/panels/${panelId}/events?limit=${limit}`, { headers: authHeaders() });
  if (!r.ok) throw new Error(`getEvents failed: ${r.status}`);
  return await r.json();
}

export async function getCommands(panelId: string, limit = 50): Promise<PanelCommand[]> {
  const r = await fetch(`${API_BASE}/api/panels/${panelId}/commands?limit=${limit}`, { headers: authHeaders() });
  if (!r.ok) throw new Error(`getCommands failed: ${r.status}`);
  return await r.json();
}

export async function unlock(panelId: string, unlockMs: number): Promise<any> {
  const idem = crypto.randomUUID();
  const r = await fetch(`${API_BASE}/api/panels/${panelId}/unlock`, {
    method: "POST",
    headers: authHeaders({
      "Content-Type": "application/json",
      "Idempotency-Key": idem
    }),
    body: JSON.stringify({
      unlock_ms: unlockMs,
      reason: "ui_unlock",
      requested_by: "user:web"
    })
  });

  if (!r.ok) {
    const text = await r.text().catch(() => "");
    throw new Error(`unlock failed: ${r.status} ${text}`);
  }
  return await r.json();
}
