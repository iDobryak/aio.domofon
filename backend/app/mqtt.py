from __future__ import annotations

import json
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

from asyncio_mqtt import Client, MqttError

from .db import upsert_state, insert_event

def parse_panel_id(topic: str) -> str | None:
    parts = topic.split("/")
    if len(parts) >= 4 and parts[0] == "domofon" and parts[1] == "panels":
        return parts[2]
    return None

@dataclass
class WsHub:
    subs: dict[str, set[asyncio.Queue]]

    def __init__(self):
        self.subs = {}

    def subscribe(self, panel_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.subs.setdefault(panel_id, set()).add(q)
        return q

    def unsubscribe(self, panel_id: str, q: asyncio.Queue):
        s = self.subs.get(panel_id)
        if not s:
            return
        s.discard(q)
        if not s:
            self.subs.pop(panel_id, None)

    async def publish(self, panel_id: str, message: dict):
        for q in list(self.subs.get(panel_id, set())):
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass

class MqttService:
    def __init__(self, host: str, port: int, username: str | None, password: str | None, hub: WsHub):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.hub = hub

        self._client: Client | None = None
        self._ack_waiters: dict[str, asyncio.Future] = {}

    async def start(self):
        asyncio.create_task(self._run_forever())

    async def _run_forever(self):
        backoff = 2
        while True:
            try:
                async with Client(
                    hostname=self.host,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    client_id="domofon-backend",
                ) as client:
                    self._client = client
                    backoff = 2

                    await client.subscribe("domofon/panels/+/state", qos=1)
                    await client.subscribe("domofon/panels/+/events", qos=0)
                    await client.subscribe("domofon/panels/+/cmd/unlock/ack", qos=1)

                    async with client.unfiltered_messages() as messages:
                        async for msg in messages:
                            panel_id = parse_panel_id(str(msg.topic))
                            if not panel_id:
                                continue

                            payload = json.loads(msg.payload.decode("utf-8", errors="replace"))

                            if str(msg.topic).endswith("/state"):
                                await upsert_state(panel_id, payload)
                                await self.hub.publish(panel_id, {"type": "state", "data": payload})

                            elif str(msg.topic).endswith("/events"):
                                ts = payload.get("ts")
                                event_type = payload.get("type", "unknown")
                                event_payload = payload.get("payload", {})
                                dt = datetime.fromisoformat(ts.replace("Z", "+00:00")) if isinstance(ts, str) else datetime.now(timezone.utc)

                                await insert_event(panel_id, event_type, event_payload, dt)
                                await self.hub.publish(panel_id, {"type": "event", "data": payload})

                            elif str(msg.topic).endswith("/cmd/unlock/ack"):
                                corr = payload.get("correlation_id")
                                if corr and corr in self._ack_waiters:
                                    fut = self._ack_waiters.pop(corr)
                                    if not fut.done():
                                        fut.set_result(payload)

            except MqttError:
                self._client = None
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)

    async def publish_unlock_and_wait_ack(self, panel_id: str, cmd: dict, timeout_s: float = 3.0) -> dict:
        if not self._client:
            raise RuntimeError("MQTT not connected")

        corr = cmd["correlation_id"]
        fut = asyncio.get_running_loop().create_future()
        self._ack_waiters[corr] = fut

        topic = f"domofon/panels/{panel_id}/cmd/unlock"
        await self._client.publish(topic, json.dumps(cmd).encode("utf-8"), qos=1, retain=False)

        try:
            return await asyncio.wait_for(fut, timeout=timeout_s)
        finally:
            self._ack_waiters.pop(corr, None)
