"""Pomocné funkce pro práci s českým časem (CET/CEST) a zkratkami dnů."""

import utime
from ds3231 import calc_weekday

# České zkratky pro zobrazení na displeji a klíče v schedule.json
DAY_ABBR_CZ = ("Po", "Út", "St", "Čt", "Pá", "So", "Ne")
DAY_KEYS = ("po", "ut", "st", "ct", "pa", "so", "ne")


def _last_sunday(year, month):
    """Vrátí den v měsíci (1..31), na který připadá poslední neděle."""
    days_in_month = 31  # Pro březen (3) a říjen (10) je vždy 31 dní
    wday = calc_weekday(year, month, days_in_month)  # 0=Po .. 6=Ne
    # Kolik dní zpět je neděle (wday == 6)?
    delta = (wday - 6) % 7
    return days_in_month - delta


def utc_to_cet_cest(utc_epoch, use_dst=True):
    """Převede UTC timestamp (sekundy od epochy) na lokální čas (CET/CEST)."""
    utc = utime.gmtime(utc_epoch)
    year = utc[0]
    offset_hours = 1  # Základní pásmo CET (UTC+1)

    if use_dst:
        march_sun = _last_sunday(year, 3)
        oct_sun = _last_sunday(year, 10)
        dst_start = utime.mktime((year, 3, march_sun, 1, 0, 0, 0, 0))
        dst_end = utime.mktime((year, 10, oct_sun, 1, 0, 0, 0, 0))
        if dst_start <= utc_epoch < dst_end:
            offset_hours = 2  # Letní čas CEST (UTC+2)

    local = utime.gmtime(utc_epoch + offset_hours * 3600)
    wday = calc_weekday(local[0], local[1], local[2])
    return (local[0], local[1], local[2], local[3], local[4], local[5], wday, local[7])


def format_date(t):
    """Formátuje datum jako YYYY-MM-DD."""
    return "{:04d}-{:02d}-{:02d}".format(t[0], t[1], t[2])


def format_hhmm(t):
    """Formátuje čas jako HH:MM."""
    return "{:02d}:{:02d}".format(t[3], t[4])
