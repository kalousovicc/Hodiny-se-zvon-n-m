"""Ovladač 8x24 LED maticového displeje pro Waveshare Pico-Clock-Green (SM16106 + SM5166P)."""

from machine import Pin, ADC
from utime import sleep_us
import uasyncio


class Glyph:
    def __init__(self, width, rows):
        self.width = width
        self.rows = rows


# Font 4x7 / 5x7 (LSB vpravo/vlevo dle orientace bitů: bit 0 je nejlevější sloupec znaku)
FONTS = {
    "0": Glyph(4, [0x06, 0x09, 0x09, 0x09, 0x09, 0x09, 0x06]),
    "1": Glyph(4, [0x04, 0x06, 0x04, 0x04, 0x04, 0x04, 0x0E]),
    "2": Glyph(4, [0x06, 0x09, 0x08, 0x04, 0x02, 0x01, 0x0F]),
    "3": Glyph(4, [0x06, 0x09, 0x08, 0x06, 0x08, 0x09, 0x06]),
    "4": Glyph(4, [0x08, 0x0C, 0x0A, 0x09, 0x0F, 0x08, 0x08]),
    "5": Glyph(4, [0x0F, 0x01, 0x07, 0x08, 0x08, 0x09, 0x06]),
    "6": Glyph(4, [0x04, 0x02, 0x01, 0x07, 0x09, 0x09, 0x06]),
    "7": Glyph(4, [0x0F, 0x09, 0x04, 0x04, 0x04, 0x04, 0x04]),
    "8": Glyph(4, [0x06, 0x09, 0x09, 0x06, 0x09, 0x09, 0x06]),
    "9": Glyph(4, [0x06, 0x09, 0x09, 0x0E, 0x08, 0x04, 0x02]),

    "A": Glyph(4, [0x06, 0x09, 0x09, 0x0F, 0x09, 0x09, 0x09]),
    "B": Glyph(4, [0x07, 0x09, 0x09, 0x07, 0x09, 0x09, 0x07]),
    "C": Glyph(4, [0x06, 0x09, 0x01, 0x01, 0x01, 0x09, 0x06]),
    "D": Glyph(4, [0x07, 0x09, 0x09, 0x09, 0x09, 0x09, 0x07]),
    "E": Glyph(4, [0x0F, 0x01, 0x01, 0x0F, 0x01, 0x01, 0x0F]),
    "F": Glyph(4, [0x0F, 0x01, 0x01, 0x0F, 0x01, 0x01, 0x01]),
    "G": Glyph(4, [0x06, 0x09, 0x01, 0x0D, 0x09, 0x09, 0x06]),
    "H": Glyph(4, [0x09, 0x09, 0x09, 0x0F, 0x09, 0x09, 0x09]),
    "I": Glyph(3, [0x07, 0x02, 0x02, 0x02, 0x02, 0x02, 0x07]),
    "J": Glyph(4, [0x0F, 0x08, 0x08, 0x08, 0x09, 0x09, 0x06]),
    "K": Glyph(4, [0x09, 0x05, 0x03, 0x01, 0x03, 0x05, 0x09]),
    "L": Glyph(4, [0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x0F]),
    "M": Glyph(5, [0x11, 0x1B, 0x15, 0x11, 0x11, 0x11, 0x11]),
    "N": Glyph(4, [0x09, 0x09, 0x0B, 0x0D, 0x09, 0x09, 0x09]),
    "O": Glyph(4, [0x06, 0x09, 0x09, 0x09, 0x09, 0x09, 0x06]),
    "P": Glyph(4, [0x07, 0x09, 0x09, 0x07, 0x01, 0x01, 0x01]),
    "Q": Glyph(5, [0x0E, 0x11, 0x11, 0x11, 0x15, 0x19, 0x0E]),
    "R": Glyph(4, [0x07, 0x09, 0x09, 0x07, 0x03, 0x05, 0x09]),
    "S": Glyph(4, [0x06, 0x09, 0x02, 0x04, 0x08, 0x09, 0x06]),
    "T": Glyph(5, [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04]),
    "U": Glyph(4, [0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x06]),
    "V": Glyph(5, [0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04]),
    "W": Glyph(5, [0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11]),
    "X": Glyph(5, [0x11, 0x0A, 0x04, 0x04, 0x04, 0x0A, 0x11]),
    "Y": Glyph(5, [0x11, 0x0A, 0x04, 0x04, 0x04, 0x04, 0x04]),
    "Z": Glyph(4, [0x0F, 0x08, 0x04, 0x02, 0x01, 0x0F, 0x00]),

    # Malá písmena pro české zkratky dnů (Po, Út, St, Čt, Pá, So, Ne)
    "a": Glyph(4, [0x00, 0x00, 0x06, 0x08, 0x0E, 0x09, 0x0E]),
    "á": Glyph(4, [0x04, 0x02, 0x06, 0x08, 0x0E, 0x09, 0x0E]),
    "e": Glyph(4, [0x00, 0x00, 0x06, 0x09, 0x0F, 0x01, 0x0E]),
    "o": Glyph(4, [0x00, 0x00, 0x06, 0x09, 0x09, 0x09, 0x06]),
    "t": Glyph(3, [0x02, 0x07, 0x02, 0x02, 0x02, 0x02, 0x04]),
    "Ú": Glyph(4, [0x0C, 0x00, 0x09, 0x09, 0x09, 0x09, 0x06]),
    "Č": Glyph(4, [0x05, 0x02, 0x06, 0x09, 0x01, 0x09, 0x06]),

    ":": Glyph(2, [0x00, 0x03, 0x03, 0x00, 0x03, 0x03, 0x00]),
    " :": Glyph(2, [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]),
    " ": Glyph(2, [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]),
    ".": Glyph(1, [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01]),
    "-": Glyph(3, [0x00, 0x00, 0x00, 0x07, 0x00, 0x00, 0x00]),
    "/": Glyph(3, [0x04, 0x04, 0x02, 0x02, 0x01, 0x01, 0x00]),
    "°": Glyph(2, [0x03, 0x03, 0x00, 0x00, 0x00, 0x00, 0x00]),
}

# Souřadnice ikon na matici 8x24
ICONS = {
    "Wifi": (0, 0, 2),
    "AlarmOn": (0, 1, 2),
    "CountDown": (0, 2, 2),
    "TempF": (0, 3, 1),
    "TempC": (1, 3, 1),
    "AM": (0, 4, 1),
    "PM": (1, 4, 1),
    "CountUp": (0, 5, 2),
    "Hourly": (0, 6, 2),
    "AutoLight": (0, 7, 2),
}

# Úrovně jasu v mikrosekundách (doba rozsvícení jednoho řádku)
BRIGHTNESS_LEVELS_US = [15, 60, 150, 350, 700, 1200]


class Display:
    """Řídí multiplexování matice 8x24 a vykreslování času, dnů a stavových ikon."""

    def __init__(self, auto_brightness=True, manual_brightness=4):
        self.a0 = Pin(16, Pin.OUT)
        self.a1 = Pin(18, Pin.OUT)
        self.a2 = Pin(22, Pin.OUT)
        self.oe = Pin(13, Pin.OUT, value=1)
        self.sdi = Pin(11, Pin.OUT)
        self.clk = Pin(10, Pin.OUT)
        self.le = Pin(12, Pin.OUT)
        self.ldr = ADC(26)

        self.leds = [[0] * 32 for _ in range(8)]
        self.auto_brightness = auto_brightness
        self.brightness_idx = max(0, min(manual_brightness, len(BRIGHTNESS_LEVELS_US) - 1))
        self.running = True
        self._scroll_lock = False

        self._update_autolight_icon()
        if self.auto_brightness:
            self.update_auto_brightness()

    def run_loop(self):
        """Hlavní multiplexovací smyčka určená ke spuštění na druhém jádru (Core 1)."""
        clk = self.clk
        sdi = self.sdi
        le = self.le
        oe = self.oe
        a0 = self.a0
        a1 = self.a1
        a2 = self.a2
        row = 0

        while self.running:
            row = (row + 1) & 0x07
            led_row = self.leds[row]
            for col in range(32):
                clk.value(0)
                sdi.value(led_row[col])
                clk.value(1)
            le.value(1)
            le.value(0)

            a0.value(row & 0x01)
            a1.value((row >> 1) & 0x01)
            a2.value((row >> 2) & 0x01)

            oe.value(0)
            sleep_us(BRIGHTNESS_LEVELS_US[self.brightness_idx])
            oe.value(1)

    def stop(self):
        self.running = False
        self.oe.value(1)

    def set_icon(self, name, enabled):
        x, y, width = ICONS[name]
        val = 1 if enabled else 0
        for w in range(width):
            self.leds[y][x + w] = val

    def _update_autolight_icon(self):
        self.set_icon("AutoLight", self.auto_brightness)

    def update_auto_brightness(self):
        """Upraví jas podle fotorezistoru na GP26."""
        if not self.auto_brightness:
            return
        raw = self.ldr.read_u16()
        if raw > 60000:
            self.brightness_idx = 0
        elif raw > 50000:
            self.brightness_idx = 1
        elif raw > 38000:
            self.brightness_idx = 2
        elif raw > 25000:
            self.brightness_idx = 3
        elif raw > 12000:
            self.brightness_idx = 4
        else:
            self.brightness_idx = 5

    def cycle_brightness(self):
        """Přepne režim jasu (Auto -> manuální stupně 0..5 -> Auto)."""
        if self.auto_brightness:
            self.auto_brightness = False
            self.brightness_idx = 0
        elif self.brightness_idx >= len(BRIGHTNESS_LEVELS_US) - 1:
            self.auto_brightness = True
            self.update_auto_brightness()
        else:
            self.brightness_idx += 1
        self._update_autolight_icon()
        return self.auto_brightness, self.brightness_idx

    def set_day_bar(self, weekday):
        """Rozsvítí horní indikátor dne v týdnu (0 = Po .. 6 = Ne)."""
        for day in range(7):
            x = 3 + day * 3
            val = 1 if day == weekday else 0
            self.leds[0][x] = val
            self.leds[0][x + 1] = val

    def clear_text_area(self):
        """Vymaže hlavní textovou oblast (sloupce 2..23, řádky 1..7) bez dotyku ikon."""
        for r in range(1, 8):
            row = self.leds[r]
            for c in range(2, 24):
                row[c] = 0

    def _measure_text(self, text):
        total = 0
        for i, ch in enumerate(text):
            glyph = FONTS.get(ch, FONTS[" "])
            total += glyph.width
            if i < len(text) - 1:
                total += 1
        return total

    def draw_text(self, text, start_x=None, clear=True):
        """Vykreslí statický text do textové oblasti (sloupce 2..23)."""
        if clear:
            self.clear_text_area()

        if start_x is None:
            width = self._measure_text(text)
            start_x = 2 + max(0, (22 - width) // 2)

        x = start_x
        for ch in text:
            glyph = FONTS.get(ch, FONTS[" "])
            for r in range(7):
                bits = glyph.rows[r]
                for c in range(glyph.width):
                    col = x + c
                    if 2 <= col < 24:
                        self.leds[r + 1][col] = (bits >> c) & 0x01
            x += glyph.width + 1

    def show_time(self, hour, minute, show_colon=True):
        """Zobrazí čas HH:MM vycentrovaný v hlavní oblasti."""
        if self._scroll_lock:
            return
        sep = ":" if show_colon else " "
        text = "{:02d}{}{:02d}".format(hour, sep, minute)
        # Pevná pozice od sloupce 2: 4+1+4+1+2+1+4+1+4 = 22 px (vyplní přesně 2..23)
        self.draw_text(text, start_x=2, clear=True)

    async def show_notice(self, text, duration_ms=2000):
        """Zobrazí krátký statický text (např. zkratku dne nebo stav VYP/ZAP)."""
        self._scroll_lock = True
        try:
            self.draw_text(text, clear=True)
            await uasyncio.sleep_ms(duration_ms)
        finally:
            self._scroll_lock = False

    async def scroll_text(self, text, step_ms=75):
        """Plynule posune delší text přes oblast sloupců 2..23."""
        self._scroll_lock = True
        try:
            # Připravíme bitmapu textu
            bitmap = [[] for _ in range(7)]
            for idx, ch in enumerate(text):
                glyph = FONTS.get(ch, FONTS[" "])
                for r in range(7):
                    bits = glyph.rows[r]
                    for c in range(glyph.width):
                        bitmap[r].append((bits >> c) & 0x01)
                    if idx < len(text) - 1:
                        bitmap[r].append(0)

            pad_left = [0] * 22
            pad_right = [0] * 22
            full_rows = [pad_left + bitmap[r] + pad_right for r in range(7)]
            total_width = len(full_rows[0])

            for offset in range(total_width - 21):
                for r in range(7):
                    dst = self.leds[r + 1]
                    src = full_rows[r]
                    for c in range(22):
                        dst[2 + c] = src[offset + c]
                await uasyncio.sleep_ms(step_ms)
        finally:
            self._scroll_lock = False
