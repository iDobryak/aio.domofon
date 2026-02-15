from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Literal, Optional
from datetime import datetime

DoorState = Literal["OPEN", "CLOSED", "UNKNOWN"]
LockState = Literal["LOCKED", "UNLOCKED", "UNKNOWN"]

class PanelState(BaseModel):
    ts: datetime
    door_state: DoorState = "CLOSED"
    lock_state: LockState = "LOCKED"
    online: bool = True
    fw: str = "0.1.0"

class UnlockCommand(BaseModel):
    correlation_id: str
    requested_by: str
    ttl_ms: int = 3000
    reason: str = "ui_unlock"
    unlock_ms: int = 1000

class Ack(BaseModel):
    correlation_id: str
    status: Literal["OK", "ERROR", "EXPIRED"] = "OK"
    performed_at: datetime
    message: Optional[str] = None

class PanelEvent(BaseModel):
    ts: datetime
    type: str = Field(..., examples=["door_unlocked", "heartbeat"])
    payload: dict = Field(default_factory=dict)
