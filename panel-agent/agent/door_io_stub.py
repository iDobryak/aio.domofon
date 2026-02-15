from __future__ import annotations
import time
from .door_io_base import DoorIO, DoorState, LockState

class StubDoorIO(DoorIO):
    def __init__(self):
        self._door_state: DoorState = "CLOSED"
        self._lock_state: LockState = "LOCKED"

    def read_door_state(self) -> DoorState:
        return self._door_state

    def read_lock_state(self) -> LockState:
        return self._lock_state

    def unlock(self, unlock_ms: int) -> None:
        self._lock_state = "UNLOCKED"
        time.sleep(max(unlock_ms, 0) / 1000.0)
        self._lock_state = "LOCKED"
