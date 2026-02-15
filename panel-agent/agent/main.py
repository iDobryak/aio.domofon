from __future__ import annotations

import os
import json
import asyncio
from datetime import datetime, timezone

from asyncio_mqtt import Client, MqttError

from .schemas import UnlockCommand, Ack, PanelEvent
from .state_machine import PanelRuntime

def topic(panel_id: str, suffix: str) -> str:
    return f"domofon/panels/{panel_id}/{suffix}"

async def publish_json(client: Client, t: str, payload: dict, qos: int = 1, retain: bool = False):
    await client.publish(t, json.dumps(payload, ensure_ascii=False).encode("utf-8"), qos=qos, retain=retain)

async def run():
    panel_id = os.getenv("PANEL_ID", "entrance-1")
    mqtt_host = os.getenv("MQTT_HOST", "localhost")
    mqtt_port = int(os.getenv("MQTT_PORT", "1883"))
    mqtt_username = os.getenv("MQTT_USERNAME") or None
    mqtt_password = os.getenv("MQTT_PASSWORD") or None

    runtime = PanelRuntime(panel_id)

    state_topic = topic(panel_id, "state")
    events_topic = topic(panel_id, "events")
    cmd_unlock_topic = topic(panel_id, "cmd/unlock")
    ack_topic = topic(panel_id, "cmd/unlock/ack")

    reconnect_interval = 2

    while True:
        try:
            async with Client(
                hostname=mqtt_host,
                port=mqtt_port,
                username=mqtt_username,
               password=mqtt_password,
                client_id=f"panel-agent-{panel_id}",
            ) as client:

                await client.subscribe(cmd_unlock_topic, qos=1)

                st = await runtime.heartbeat()
                await publish_json(client, state_topic, st.model_dump(mode="json"), qos=1, retain=True)

                async def heartbeat_loop():
                    while True:
                        st = await runtime.heartbeat()
                        await publish_json(client, state_topic, st.model_dump(mode="json"), qos=1, retain=True)
                        await publish_json(client, events_topic, PanelEvent(
                            ts=datetime.now(timezone.utc),
                            type="heartbeat",
                            payload={},
                        ).model_dump(mode="json"), qos=0, retain=False)
                        await asyncio.sleep(5)

                hb_task = asyncio.create_task(heartbeat_loop())

                async with client.unfiltered_messages() as messages:
                    async for msg in messages:
                        if str(msg.topic) != cmd_unlock_topic:
                            continue

                        raw = msg.payload.decode("utf-8", errors="replace")
                        now = datetime.now(timezone.utc)

                        try:
                            cmd = UnlockCommand.model_validate_json(raw)
                            events = await runtime.do_unlock(cmd)

                            ack = Ack(
                                correlation_id=cmd.correlation_id,
                                status="OK",
                                performed_at=now,
                            )
                            await publish_json(client, ack_topic, ack.model_dump(mode="json"), qos=1, retain=False)

                            for e in events:
                                await publish_json(client, events_topic, e.model_dump(mode="json"), qos=0, retain=False)

                            st = await runtime.heartbeat()
                            await publish_json(client, state_topic, st.model_dump(mode="json"), qos=1, retain=True)

                        except Exception as e:
                            ack = Ack(
                                correlation_id="unknown",
                                status="ERROR",
                                performed_at=now,
                                message=str(e),
                            )
                            await publish_json(client, ack_topic, ack.model_dump(mode="json"), qos=1, retain=False)

                hb_task.cancel()

        except MqttError:
            await asyncio.sleep(reconnect_interval)
            reconnect_interval = min(reconnect_interval * 2, 30)

def main():
    asyncio.run(run())

if __name__ == "__main__":
    main()
