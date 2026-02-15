from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Header, Depends
from pydantic import BaseModel

from .db import (
    init_db, get_state, get_events, get_commands,
    insert_command_idempotent, update_command_ack
)
from .mqtt import WsHub, MqttService
from .security import create_access_token, check_admin_credentials, get_current_user, get_user_from_ws_token

app = FastAPI(title="Domofon Backend MVP Secure")

hub = WsHub()
mqtt_service: MqttService | None = None

class LoginReq(BaseModel):
    username: str
    password: str

class LoginResp(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UnlockReq(BaseModel):
    unlock_ms: int = 1000
    reason: str = "ui_unlock"
    requested_by: str = "user:demo"

@app.on_event("startup")
async def on_startup():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise RuntimeError("DATABASE_URL is required")

    dsn = db_url.replace("postgresql+asyncpg://", "postgresql://")
    await init_db(dsn)

    global mqtt_service
    mqtt_url = os.getenv("MQTT_URL", "mqtt://localhost:1883")
    host_port = mqtt_url.replace("mqtt://", "")
    host, port_s = host_port.split(":")
    port = int(port_s)

    mqtt_service = MqttService(
        host=host,
        port=port,
        username=os.getenv("MQTT_USERNAME") or None,
        password=os.getenv("MQTT_PASSWORD") or None,
        hub=hub,
    )
    await mqtt_service.start()

async def publish_command(panel_id: str, cmd_row: dict):
    await hub.publish(panel_id, {"type": "command", "data": cmd_row})

@app.post("/api/auth/login", response_model=LoginResp)
async def login(req: LoginReq):
    if not check_admin_credentials(req.username, req.password):
        raise HTTPException(status_code=401, detail="Bad credentials")
    token = create_access_token(sub=f"user:{req.username}", ttl_minutes=12*60)
    return LoginResp(access_token=token)

@app.get("/api/panels/{panel_id}/state")
async def api_get_state(panel_id: str, _user: str = Depends(get_current_user)):
    st = await get_state(panel_id)
    if not st:
        raise HTTPException(status_code=404, detail="No state yet")
    return st

@app.get("/api/panels/{panel_id}/events")
async def api_get_events(panel_id: str, limit: int = 100, _user: str = Depends(get_current_user)):
    return await get_events(panel_id, limit=min(max(limit, 1), 500))

@app.get("/api/panels/{panel_id}/commands")
async def api_get_commands(panel_id: str, limit: int = 50, _user: str = Depends(get_current_user)):
    return await get_commands(panel_id, limit=min(max(limit, 1), 200))

@app.post("/api/panels/{panel_id}/unlock")
async def api_unlock(
    panel_id: str,
    req: UnlockReq,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: str = Depends(get_current_user),
):
    if mqtt_service is None:
        raise HTTPException(status_code=503, detail="MQTT not ready")

    correlation_id = str(uuid.uuid4())
    cmd = {
        "correlation_id": correlation_id,
        "requested_by": req.requested_by or user,
        "ttl_ms": 3000,
        "reason": req.reason,
        "unlock_ms": req.unlock_ms,
        "ts": datetime.now(timezone.utc).isoformat(),
    }

    row, created = await insert_command_idempotent(
        correlation_id=correlation_id,
        panel_id=panel_id,
        cmd_type="UNLOCK",
        req_json=cmd,
        idempotency_key=idempotency_key,
    )

    if not created:
        return {"idempotent_replay": True, "command_row": row}

    await publish_command(panel_id, row)

    try:
        ack = await mqtt_service.publish_unlock_and_wait_ack(panel_id, cmd, timeout_s=3.0)
        status = "OK" if ack.get("status") == "OK" else "ERROR"

        row_final = await update_command_ack(row["correlation_id"], status, ack)
        await publish_command(panel_id, row_final)

        return {"idempotent_replay": False, "command": cmd, "ack": ack}

    except Exception as e:
        row_timeout = await update_command_ack(row["correlation_id"], "TIMEOUT", None)
        await publish_command(panel_id, row_timeout)
        raise HTTPException(status_code=504, detail=f"Unlock timeout or error: {e}")

@app.websocket("/ws/panels/{panel_id}")
async def ws_panels(panel_id: str, ws: WebSocket):
    # token в query: /ws/panels/{id}?token=...
    token = ws.query_params.get("token")
    _user = get_user_from_ws_token(token)

    await ws.accept()
    q = hub.subscribe(panel_id)
    try:
        st = await get_state(panel_id)
        if st:
            await ws.send_json({"type": "state", "data": st})

        while True:
            msg = await q.get()
            await ws.send_json(msg)
    except WebSocketDisconnect:
        pass
    finally:
        hub.unsubscribe(panel_id, q)
