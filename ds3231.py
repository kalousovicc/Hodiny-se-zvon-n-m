"""Ovladač přesného RTC obvodu DS3231 pro Waveshare Pico-Clock-Green."""

from machine import Pin, SoftI2C
import utime

DS3231_I2C_ADDR = 0x68
DEFAULT_SDA_PIN = 6
DEFAULT_SCL_PIN = 7


def _bcd2dec(bcd):
    return ((bcd >> 4) * 10) + (bcd & 0x0F)


def _dec2bcd(dec):
    tens, units = divmod(dec, 10)
    return (tens << 4) + units


def calc_weekday(year, month, day):
    """Vypočítá den v týdnu (0 = Po .. 6 = Ne) dle gregoriánského kalendáře."""
    t = (0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4)
    y = year - (1 if month < 3 else 0)
    # Neděle = 0 v Sakamotově vzorci -> převedeme na 0 = Pondělí .. 6 = Neděle
    sun0 = (y + y // 4 - y // 100 + y // 400 + t[month - 1] + day) % 7
    return (sun0 - 1) % 7


class DS3231:
    """Komunikace s RTC čipem DS3231 a jeho interním teploměrem přes I2C."""

    def __init__(self, sda_pin=DEFAULT_SDA_PIN, scl_pin=DEFAULT_SCL_PIN, freq=100000):
        self.i2c = SoftI2C(scl=Pin(scl_pin), sda=Pin(sda_pin), freq=freq)
        self._buf = bytearray(7)
        devices = self.i2c.scan()
        if DS3231_I2C_ADDR not in devices:
            raise RuntimeError("DS3231 nebyl nalezen na I2C sbernici (adresa 0x68).")

    def get_time(self):
        """Vrátí n-tici (year, month, day, hour, minute, second, weekday, 0)."""
        self.i2c.readfrom_mem_into(DS3231_I2C_ADDR, 0x00, self._buf)
        data = self._buf
        second = _bcd2dec(data[0] & 0x7F)
        minute = _bcd2dec(data[1] & 0x7F)
        if data[2] & 0x40:
            hour = _bcd2dec(data[2] & 0x1F)
            if data[2] & 0x20:
                hour = (hour % 12) + 12
        else:
            hour = _bcd2dec(data[2] & 0x3F)
        day = _bcd2dec(data[4] & 0x3F)
        month = _bcd2dec(data[5] & 0x1F)
        year = _bcd2dec(data[6]) + (2000 if (data[5] & 0x80) else 1900)
        weekday = calc_weekday(year, month, day)
        return (year, month, day, hour, minute, second, weekday, 0)

    def save_time(self, t):
        """Uloží čas (year, month, day, hour, minute, second, ...)."""
        year, month, day, hour, minute, second = t[0], t[1], t[2], t[3], t[4], t[5]
        weekday = calc_weekday(year, month, day)

        payload = bytearray(7)
        payload[0] = _dec2bcd(second)
        payload[1] = _dec2bcd(minute)
        payload[2] = _dec2bcd(hour)  # 24h režim
        payload[3] = _dec2bcd(weekday + 1)  # Registr DS3231 používá 1..7
        payload[4] = _dec2bcd(day)
        if year >= 2000:
            payload[5] = _dec2bcd(month) | 0x80
            payload[6] = _dec2bcd(year - 2000)
        else:
            payload[5] = _dec2bcd(month)
            payload[6] = _dec2bcd(year - 1900)

        self.i2c.writeto_mem(DS3231_I2C_ADDR, 0x00, payload)

    def sync_system_rtc(self):
        """Nastaví interní RTC mikrokontroléru RP2040 podle DS3231."""
        import machine
        y, m, d, hh, mm, ss, wday, _ = self.get_time()
        machine.RTC().datetime((y, m, d, wday, hh, mm, ss, 0))
        return utime.localtime()

    def get_temperature(self):
        """Vrátí teplotu čipu DS3231 ve °C (rozlišení 0,25 °C)."""
        raw = self.i2c.readfrom_mem(DS3231_I2C_ADDR, 0x11, 2)
        val = (raw[0] << 8) | raw[1]
        if val & 0x8000:
            val -= 0x10000
        return (val >> 6) * 0.25
