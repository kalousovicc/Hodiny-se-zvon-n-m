"""Správa rozvrhu zvonění (JSON), manuálního vypnutí na dnešní den a zvukových vzorů."""

import ujson
import uos
from time_utils import DAY_KEYS, format_date, format_hhmm

SCHEDULE_FILE = "schedule.json"
DEFAULT_PATTERNS = {
    "hodina": [1800],
    "prestavka": [250, 150, 250, 150, 250, 150, 700],
    "mute_ack": [120, 100, 120],
    "unmute_ack": [250],
}


class BellManager:
    """Vyhodnocuje rozvrh zvonění a řídí stav vypnutí na aktuální den."""

    def __init__(self, schedule_path=SCHEDULE_FILE):
        self.schedule_path = schedule_path
        self.schedule = self._default_schedule()
        self.muted_today = False
        self.muted_date = ""
        self._last_triggered = None  # (YYYY-MM-DD, HH:MM)
        self._last_checked_date = ""
        self.load_schedule()

    def _default_schedule(self):
        return {
            "enabled": True,
            "days": {k: (k not in ("so", "ne")) for k in DAY_KEYS},
            "disabled_dates": [],
            "patterns": dict(DEFAULT_PATTERNS),
            "bells": [],
        }

    def _validate_and_normalize(self, data):
        if not isinstance(data, dict):
            raise ValueError("Korenovy objekt rozvrhu musi byt JSON slovnik.")

        days = {}
        raw_days = data.get("days", {})
        for k in DAY_KEYS:
            days[k] = bool(raw_days.get(k, k not in ("so", "ne")))

        patterns = dict(DEFAULT_PATTERNS)
        raw_patterns = data.get("patterns", {})
        if isinstance(raw_patterns, dict):
            for name, seq in raw_patterns.items():
                if isinstance(seq, list) and len(seq) > 0:
                    patterns[str(name)] = [int(x) for x in seq]

        bells = []
        for item in data.get("bells", []):
            if not isinstance(item, dict):
                continue
            t_str = str(item.get("time", "")).strip()
            if len(t_str) != 5 or t_str[2] != ":":
                continue
            hh = int(t_str[:2])
            mm = int(t_str[3:])
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                continue
            bells.append({
                "time": "{:02d}:{:02d}".format(hh, mm),
                "pattern": str(item.get("pattern", "hodina")),
                "label": str(item.get("label", "")),
                "enabled": bool(item.get("enabled", True)),
            })

        # Seřadíme zvonění chronologicky pro snadné určení příštího zvonění
        bells.sort(key=lambda b: b["time"])

        disabled_dates = [str(d) for d in data.get("disabled_dates", [])]

        return {
            "enabled": bool(data.get("enabled", True)),
            "days": days,
            "disabled_dates": disabled_dates,
            "patterns": patterns,
            "bells": bells,
        }

    def load_schedule(self):
        """Načte a ověří schedule.json z flash paměti."""
        try:
            with open(self.schedule_path, "r") as f:
                raw = ujson.load(f)
            self.schedule = self._validate_and_normalize(raw)
            print("Rozvrh nacten:", len(self.schedule["bells"]), "zvoneni.")
            return True
        except Exception as exc:
            print("Chyba pri nacitani schedule.json:", exc)
            return False

    def save_schedule(self, new_data):
        """Validuje a bezpečně uloží nový rozvrh do schedule.json."""
        normalized = self._validate_and_normalize(new_data)
        tmp_path = self.schedule_path + ".tmp"
        with open(tmp_path, "w") as f:
            ujson.dump(normalized, f)
        try:
            uos.remove(self.schedule_path)
        except OSError:
            pass
        uos.rename(tmp_path, self.schedule_path)
        self.schedule = normalized
        return True

    def set_global_enabled(self, enabled):
        """Zapne nebo vypne zvonění trvale v schedule.json."""
        updated = dict(self.schedule)
        updated["enabled"] = bool(enabled)
        self.save_schedule(updated)

    def handle_midnight_rollover(self, now_tuple):
        """O půlnoci automaticky zruší manuální vypnutí z předchozího dne."""
        today_str = format_date(now_tuple)
        if self._last_checked_date and today_str != self._last_checked_date:
            if self.muted_today:
                print("Pulnoc: zvoneni na dnes automaticky znovu aktivovano.")
            self.muted_today = False
            self.muted_date = ""
        self._last_checked_date = today_str

    def set_muted_today(self, muted, now_tuple):
        """Nastaví stav vypnutí zvonění pro aktuální den."""
        today_str = format_date(now_tuple)
        self.muted_today = bool(muted)
        self.muted_date = today_str if self.muted_today else ""
        return self.muted_today

    def toggle_muted_today(self, now_tuple):
        """Přepne manuální vypnutí zvonění pro aktuální den."""
        return self.set_muted_today(not self.muted_today, now_tuple)

    def is_day_active(self, now_tuple):
        """Vrátí True, pokud má zvonění v dnešní den obecně zvonit."""
        if not self.schedule["enabled"]:
            return False
        today_str = format_date(now_tuple)
        if today_str in self.schedule["disabled_dates"]:
            return False
        wday = now_tuple[6]
        return bool(self.schedule["days"].get(DAY_KEYS[wday], False))

    def get_pattern(self, name):
        """Vrátí pole délek impulzů pro daný název vzoru."""
        patterns = self.schedule["patterns"]
        if name in patterns:
            return patterns[name]
        return DEFAULT_PATTERNS.get(name, DEFAULT_PATTERNS["hodina"])

    def check_bell(self, now_tuple):
        """Zkontroluje, zda má v aktuální minutě zazvonit; vrátí (pattern_name, bell_dict) nebo None."""
        self.handle_midnight_rollover(now_tuple)

        if self.muted_today or not self.is_day_active(now_tuple):
            return None

        # Spouštíme v prvních 5 sekundách minuty, ochrana _last_triggered zabrání opakování
        if now_tuple[5] > 5:
            return None

        today_str = format_date(now_tuple)
        hhmm = format_hhmm(now_tuple)
        key = (today_str, hhmm)
        if self._last_triggered == key:
            return None

        for bell in self.schedule["bells"]:
            if bell["enabled"] and bell["time"] == hhmm:
                self._last_triggered = key
                return bell["pattern"], bell
        return None

    def get_next_bell(self, now_tuple):
        """Vrátí slovník nejbližšího dnešního zvonění, nebo None."""
        if not self.is_day_active(now_tuple) or self.muted_today:
            return None
        current_hhmm = format_hhmm(now_tuple)
        for bell in self.schedule["bells"]:
            if bell["enabled"] and bell["time"] > current_hhmm:
                return bell
        return None

    def get_status_text(self, now_tuple):
        """Krátký popis stavu zvonění pro Home Assistant / diagnostiku."""
        if not self.schedule["enabled"]:
            return "Vypnuto trvale"
        if self.muted_today:
            return "Vypnuto na dnes"
        if not self.is_day_active(now_tuple):
            return "Dnes se nezvoni"
        nxt = self.get_next_bell(now_tuple)
        if nxt:
            return "Aktivni (dalsi {})".format(nxt["time"])
        return "Aktivni (dnes jiz hotovo)"
