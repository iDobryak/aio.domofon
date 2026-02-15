from __future__ import annotations
import time
import os

from .door_io_base import DoorIO, DoorState, LockState

class GpioDoorIO(DoorIO):
    """Заготовка под реальный SBC.

    Требует библиотеку GPIO:
    - Raspberry Pi: RPi.GPIO
    - или заменить на gpiozero/periphery под ваше железо

    ENV:
    - RELAY_PIN (int)
    - REED_PIN (int)  # геркон, опционально
    """

    def __init__(self):
        self.relay_pin = int(os.getenv("RELAY_PIN", "17"))
        self.reed_pin = os.getenv("REED_PIN")
        self.reed_pin = int(self.reed_pin) if self.reed_pin else None

        try:
            import RPi.GPIO as GPIO  # type: ignore
        except Exception as e:
            raise RuntimeError("RPi.GPIO not available. Install it on SBC or implement your GPIO backend.") from e

        self.GPIO = GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.relay_pin, GPIO.OUT, initial=GPIO.LOW)

        if self.reed_pin is not None:
            GPIO.setup(self.reed_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    def read_door_state(self) -> DoorState:
        if self.reed_pin is None:
            return "UNKNOWN"
        val = self.GPIO.input(self.reed_pin)
        # зависит от схемы. Предположим: 0 = OPEN, 1 = CLOSED
        return "OPEN" if val == 0 else "CLOSED"

    def read_lock_state(self) -> LockState:
        # Обычно "замок" не имеет датчика. Вернём UNKNOWN.
        return "UNKNOWN"

    def unlock(self, unlock_ms: int) -> None:
        # импульс на реле
        self.GPIO.output(self.relay_pin, self.GPIO.HIGH)
        time.sleep(max(unlock_ms, 0) / 1000.0)
        self.GPIO.output(self.relay_pin, self.GPIO.LOW)
