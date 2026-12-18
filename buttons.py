"""Ovladač tlačítek na desce Waveshare Pico-Clock-Green (SET=GP2, UP=GP17, DOWN=GP15)."""

from machine import Pin
import time
import uasyncio

BUTTON_PINS = {
    "set": 2,
    "up": 17,
    "down": 15,
}


class Buttons:
    """Sleduje tlačítka s debouncingem a rozlišuje krátký a dlouhý stisk."""

    def __init__(self, debounce_ms=35, long_press_ms=1200):
        self.debounce_ms = debounce_ms
        self.long_press_ms = long_press_ms
        self._buttons = {}
        for name, pin_num in BUTTON_PINS.items():
            self._buttons[name] = {
                "pin": Pin(pin_num, Pin.IN, Pin.PULL_UP),
                "pressed": False,
                "press_start": 0,
                "long_fired": False,
                "short_cb": None,
                "long_cb": None,
            }

    def on_short_press(self, name, callback):
        self._buttons[name]["short_cb"] = callback

    def on_long_press(self, name, callback):
        self._buttons[name]["long_cb"] = callback

    async def _invoke(self, cb):
        if cb is None:
            return
        res = cb()
        if hasattr(res, "send"):  # korutina
            await res

    async def poll_loop(self):
        """Asynchronní smyčka obsluhy tlačítek."""
        while True:
            now = time.ticks_ms()
            for btn in self._buttons.values():
                val = btn["pin"].value()  # 0 = stisknuto
                if val == 0:
                    if not btn["pressed"]:
                        btn["pressed"] = True
                        btn["press_start"] = now
                        btn["long_fired"] = False
                    elif not btn["long_fired"]:
                        if time.ticks_diff(now, btn["press_start"]) >= self.long_press_ms:
                            btn["long_fired"] = True
                            await self._invoke(btn["long_cb"])
                else:
                    if btn["pressed"]:
                        elapsed = time.ticks_diff(now, btn["press_start"])
                        btn["pressed"] = False
                        if not btn["long_fired"] and elapsed >= self.debounce_ms:
                            await self._invoke(btn["short_cb"])
            await uasyncio.sleep_ms(20)
