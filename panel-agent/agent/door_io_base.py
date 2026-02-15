from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Literal

DoorState = Literal["OPEN", "CLOSED", "UNKNOWN"]
LockState = Literal["LOCKED", "UNLOCKED", "UNKNOWN"]

class DoorIO(ABC):
    @abstractmethod
    def read_door_state(self) -> DoorState:
        ...

    @abstractmethod
    def read_lock_state(self) -> LockState:
        ...

    @abstractmethod
    def unlock(self, unlock_ms: int) -> None:
        ...
