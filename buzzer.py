"""Ovladač integrovaného bzučáku na Waveshare Pico-Clock-Green (GP14)."""

from machine import Pin
import uasyncio

BUZZER_PIN = 14


class Buzzer:
    """Neblokující přehrávač zvukových vzorů pro aktivní bzučák."""

    def __init__(self, pin_num=BUZZER_PIN):
        self.pin = Pin(pin_num, Pin.OUT, value=0)
        self._task = None

    def off(self):
        self.pin.value(0)

    def stop(self):
        if self._task is not None:
            self._task.cancel()
            self._task = None
        self.pin.value(0)

    async def _play_async(self, pattern):
        try:
            for idx, duration_ms in enumerate(pattern):
                if duration_ms <= 0:
                    continue
                is_on = (idx % 2 == 0)
                self.pin.value(1 if is_on else 0)
                await uasyncio.sleep_ms(int(duration_ms))
        finally:
            self.pin.value(0)
            self._task = None

    def play_pattern(self, pattern):
        """Spustí přehrání vzoru [on_ms, off_ms, on_ms, ...] na pozadí."""
        self.stop()
        if not pattern:
            return
        self._task = uasyncio.create_task(self._play_async(pattern))
