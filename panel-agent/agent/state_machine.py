from __future__ import annotations
import asyncio
from datetime import datetime, timezone
import os

from .schemas import PanelState, PanelEvent, UnlockCommand
from .door_io_base import DoorIO
from .door_io_stub import StubDoorIO
from .door_io_gpio import GpioDoorIO

def build_door_io() -> DoorIO:
    mode = os.getenv("DOOR_IO", "stub").lower()
    if mode == "gpio":
        return GpioDoorIO()
    return StubDoorIO()

class PanelRuntime:
    def __init__(self, panel_id: str):
        self.panel_id = panel_id
        self.door_io: DoorIO = build_door_io()
        self.state = PanelState(ts=datetime.now(timezone.utc))
        self._lock = asyncio.Lock()

    async def heartbeat(self) -> PanelState:
        async with self._lock:
            self.state.ts = datetime.now(timezone.utc)
            self.state.online = True
            # читаем состояния из IO слоя
            try:
                self.state.door_state = self.door_io.read_door_state()  # type: ignore
                self.state.lock_state = self.door_io.read_lock_state()  # type: ignore
            except Exception:
                self.state.door_state = "UNKNOWN"
                self.state.lock_state = "UNKNOWN"
            return self.state

    async def do_unlock(self, cmd: UnlockCommand) -> list[PanelEvent]:
        events: list[PanelEvent] = []
        async with self._lock:
            self.state.ts = datetime.now(timezone.utc)

        # unlock выполняем вне lock (может sleep)
        self.door_io.unlock(cmd.unlock_ms)

        now = datetime.now(timezone.utc)
        events.append(PanelEvent(
            ts=now,
            type="door_unlock_triggered",
            payload={"reason": cmd.reason, "unlock_ms": cmd.unlock_ms, "by": cmd.requested_by},
        ))

        # после unlock — обновим heartbeat/state
        await self.heartbeat()
        return events
