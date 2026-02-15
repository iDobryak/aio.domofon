import React, { useEffect, useRef, useState } from "react";
import { DoorCard } from "../components/DoorCard";
import { EventsFeed } from "../components/EventsFeed";
import { CommandsFeed } from "../components/CommandsFeed";
import { getCommands, getEvents, getState, unlock, login, type PanelCommand, type PanelEvent, type PanelState } from "../api/client";
import { connectPanelWs, type WsMessage } from "../api/ws";
import { clearToken, getToken, setToken } from "../api/auth";

function LoginCard({ onLoggedIn }: { onLoggedIn: () => void }) {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function doLogin() {
    setBusy(true);
    setError(null);
    try {
      const resp = await login(username, password);
      setToken(resp.access_token);
      onLoggedIn();
    } catch (e: any) {
      setError(e?.message ?? "login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ border: "1px solid #e5e5e5", borderRadius: 16, padding: 16, display: "grid", gap: 10 }}>
      <div style={{ fontSize: 18, fontWeight: 800 }}>Login</div>

      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <input value={username} onChange={(e) => setUsername(e.target.value)}
          placeholder="username"
          style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #ddd", flex: "1 1 200px" }} />
        <input value={password} onChange={(e) => setPassword(e.target.value)}
          placeholder="password" type="password"
          style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #ddd", flex: "1 1 200px" }} />
        <button disabled={busy} onClick={doLogin}
          style={{ padding: "8px 12px", borderRadius: 10, border: "1px solid #ddd", background: "white", cursor: "pointer", fontWeight: 700 }}>
          {busy ? "..." : "Login"}
        </button>
      </div>

      {error ? <div style={{ fontSize: 12, color: "#b00020" }}>{error}</div> : null}
      <div style={{ fontSize: 12, color: "#666" }}>
        По умолчанию: admin/admin (см. env backend: ADMIN_USER/ADMIN_PASS)
      </div>
    </div>
  );
}

export function Panel() {
  const [panelId, setPanelId] = useState("entrance-1");
  const [state, setState] = useState<PanelState | null>(null);
  const [events, setEvents] = useState<PanelEvent[]>([]);
  const [commands, setCommands] = useState<PanelCommand[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [authed, setAuthed] = useState<boolean>(() => !!getToken());

  const wsRef = useRef<WebSocket | null>(null);

  async function loadInitial(id: string) {
    setError(null);
    try {
      const [st, ev, cmd] = await Promise.all([
        getState(id).catch(() => null),
        getEvents(id, 50).catch(() => []),
        getCommands(id, 50).catch(() => [])
      ]);

      setState(st);
      setEvents(ev.slice().reverse());
      setCommands(cmd.slice().reverse());
    } catch (e: any) {
      if (String(e?.message || "").includes("401")) {
        setAuthed(false);
      }
      setError(e?.message ?? "Failed to load");
    }
  }

  function attachWs(id: string) {
    wsRef.current?.close();
    const ws = connectPanelWs(id, (msg: WsMessage) => {
      if (msg.type === "state") {
        setState(msg.data);
      } else if (msg.type === "event") {
        const data = msg.data as PanelEvent;
        setEvents((prev) => [...prev.slice(-199), data]);
      } else if (msg.type === "command") {
        const c = msg.data as PanelCommand;
        setCommands((prev) => {
          const idx = prev.findIndex((x) => x.correlation_id === c.correlation_id);
          if (idx >= 0) {
            const next = prev.slice();
            next[idx] = { ...next[idx], ...c };
            return next;
          }
          return [...prev.slice(-199), c];
        });
      }
    });

    wsRef.current = ws;
    ws.onclose = () => {
      setTimeout(() => {
        if (wsRef.current === ws) attachWs(id);
      }, 1000);
    };
  }

  useEffect(() => {
    if (!authed) return;
    loadInitial(panelId);
    attachWs(panelId);
    return () => wsRef.current?.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authed]);

  async function onUnlock(ms: number) {
    setBusy(true);
    setError(null);
    try {
      await unlock(panelId, ms);
    } catch (e: any) {
      if (String(e?.message || "").includes("401")) {
        setAuthed(false);
      }
      setError(e?.message ?? "Unlock failed");
    } finally {
      setBusy(false);
    }
  }

  if (!authed) {
    return (
      <div style={{ maxWidth: 980, margin: "0 auto", padding: 16, display: "grid", gap: 14 }}>
        <div style={{ fontSize: 22, fontWeight: 800 }}>Domofon Panel (MVP Secure)</div>
        <LoginCard onLoggedIn={() => setAuthed(true)} />
      </div>
    );
  }

  return (
    <div style={{ maxWidth: 980, margin: "0 auto", padding: 16, display: "grid", gap: 14 }}>
      <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        <div style={{ fontSize: 22, fontWeight: 800 }}>Domofon Panel (MVP Secure)</div>

        <div style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
          <label style={{ fontSize: 12, color: "#666" }}>panelId</label>
          <input
            value={panelId}
            onChange={(e) => setPanelId(e.target.value)}
            style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #ddd" }}
          />
          <button
            onClick={() => {
              loadInitial(panelId);
              attachWs(panelId);
            }}
            style={{ padding: "8px 12px", borderRadius: 10, border: "1px solid #ddd", background: "white", cursor: "pointer", fontWeight: 600 }}
          >
            Connect
          </button>

          <button
            onClick={() => {
              clearToken();
              wsRef.current?.close();
              setAuthed(false);
            }}
            style={{ padding: "8px 12px", borderRadius: 10, border: "1px solid #ddd", background: "white", cursor: "pointer", fontWeight: 700 }}
          >
            Logout
          </button>
        </div>
      </div>

      <DoorCard panelId={panelId} state={state} onUnlock={onUnlock} busy={busy} error={error} />
      <CommandsFeed commands={commands} />
      <EventsFeed events={events} />
    </div>
  );
}
