"""Hlavní modul maturitního projektu: Školní hodiny se zvoněním (Pico-Clock-Green)."""

import _thread
import time
import uasyncio
import ujson

from bell_manager import BellManager
from buttons import Buttons
from buzzer import Buzzer
from display import Display
from ds3231 import DS3231
from ha_mqtt import HomeAssistantMQTT
from network_service import NetworkService
from time_utils import DAY_ABBR_CZ, format_hhmm

CONFIG_FILE = "config.json"


def load_config():
    try:
        with open(CONFIG_FILE, "r") as f:
            return ujson.load(f)
    except Exception as exc:
        print("Nelze nacist config.json, pouzivam vychozi hodnoty:", exc)
        return {}


class SchoolClockApp:
    def __init__(self):
        self.cfg = load_config()
        disp_cfg = self.cfg.get("display", {})

        self.rtc = DS3231()
        self.rtc.sync_system_rtc()

        self.display = Display(
            auto_brightness=disp_cfg.get("auto_brightness", True),
            manual_brightness=disp_cfg.get("manual_brightness", 4),
        )
        self.buzzer = Buzzer()
        self.buttons = Buttons()
        self.bell_manager = BellManager()

        self.net = NetworkService(
            self.cfg.get("wifi", {}),
            self.cfg.get("ntp", {}),
            self.rtc,
        )
        self.mqtt = HomeAssistantMQTT(
            self.cfg.get("mqtt", {}),
            self.bell_manager,
            self.rtc,
            self.net,
            callbacks={
                "set_muted_today": self._mqtt_set_muted,
                "ring_test": self._trigger_test_ring,
                "sync_ntp": self._trigger_ntp_sync,
                "notify_schedule_updated": self._on_schedule_updated,
            },
        )

        self.blink_colon = bool(disp_cfg.get("blink_colon", True))
        self.day_text_interval = int(disp_cfg.get("show_day_text_interval_sec", 30))
        self.day_text_duration = int(disp_cfg.get("show_day_text_duration_ms", 2000))
        self._colon_state = True
        self._mute_blink_state = True
        self._last_day_notice_ms = time.ticks_ms()

        self._bind_buttons()

    def _bind_buttons(self):
        # SET (GP2): krátký stisk vypne/zapne zvonění na dnešní den, dlouhý stisk test
        self.buttons.on_short_press("set", self._on_toggle_mute_today)
        self.buttons.on_long_press("set", lambda: self._trigger_test_ring("prestavka"))

        # UP (GP17): krátký stisk přepne jas, dlouhý stisk vynutí NTP synchronizaci
        self.buttons.on_short_press("up", self._on_cycle_brightness)
        self.buttons.on_long_press("up", self._trigger_ntp_sync)

        # DOWN (GP15): krátký stisk ukáže den v týdnu a příští zvonění, dlouhý reload JSON
        self.buttons.on_short_press("down", self._on_show_info)
        self.buttons.on_long_press("down", self._on_reload_schedule)

    def _now(self):
        try:
            return self.rtc.get_time()
        except Exception:
            import utime
            return utime.localtime()

    def _set_muted_today(self, muted, with_audio=True):
        now = self._now()
        state = self.bell_manager.set_muted_today(muted, now)
        if with_audio:
            ack = "mute_ack" if state else "unmute_ack"
            self.buzzer.play_pattern(self.bell_manager.get_pattern(ack))
        uasyncio.create_task(self.display.show_notice("VYP" if state else "ZAP", 1500))
        self.mqtt.publish_state()

    def _mqtt_set_muted(self, muted):
        self._set_muted_today(muted, with_audio=False)

    async def _on_toggle_mute_today(self):
        now = self._now()
        self._set_muted_today(not self.bell_manager.muted_today, with_audio=True)
        print("Zvoneni dnes vypnuto:" if self.bell_manager.muted_today else "Zvoneni dnes aktivni", now)

    def _trigger_test_ring(self, pattern="prestavka"):
        self.buzzer.play_pattern(self.bell_manager.get_pattern(pattern))
        uasyncio.create_task(self.display.show_notice("TEST", 1500))

    def _trigger_ntp_sync(self):
        uasyncio.create_task(self._async_ntp_sync())

    async def _async_ntp_sync(self):
        if not self.net.is_connected():
            await self.net.connect_wifi()
        ok = self.net.sync_ntp()
        await self.display.show_notice("NTP" if ok else "ERR", 1500)
        self.mqtt.publish_state()

    def _on_schedule_updated(self):
        uasyncio.create_task(self.display.show_notice("JSON", 1500))

    async def _on_cycle_brightness(self):
        auto, idx = self.display.cycle_brightness()
        msg = "AUTO" if auto else "JAS {}".format(idx + 1)
        await self.display.show_notice(msg, 1000)

    async def _on_show_info(self):
        now = self._now()
        day_cz = DAY_ABBR_CZ[now[6]]
        if self.bell_manager.muted_today:
            info = "{} VYP".format(day_cz)
        else:
            nxt = self.bell_manager.get_next_bell(now)
            info = "{} {}".format(day_cz, nxt["time"]) if nxt else "{} ---".format(day_cz)
        await self.display.scroll_text(info, step_ms=65)

    async def _on_reload_schedule(self):
        ok = self.bell_manager.load_schedule()
        self.mqtt.publish_state()
        await self.display.show_notice("JSON" if ok else "ERR", 1500)

    async def clock_and_bell_loop(self):
        """Hlavní 500ms smyčka: displej, kontrola zvonění a automatický jas."""
        last_brightness_ms = time.ticks_ms()

        while True:
            now = self._now()
            wday = now[6]

            # Zkontrolujeme zvonění (vč. půlnoční reaktivace)
            bell_event = self.bell_manager.check_bell(now)
            if bell_event is not None:
                pattern_name, bell = bell_event
                print("ZVONENI:", format_hhmm(now), pattern_name, bell.get("label", ""))
                self.buzzer.play_pattern(self.bell_manager.get_pattern(pattern_name))
                self.mqtt.publish_state()

            # Aktualizace indikátorů na LED matici
            self.display.set_day_bar(wday)
            self.display.set_icon("Wifi", self.net.is_connected())
            self.display.set_icon("Hourly", self.bell_manager.schedule["enabled"])

            if self.bell_manager.muted_today:
                # Vizuální indikace „zvonění vypnuto na dnes“: blikání ikony AlarmOn
                self._mute_blink_state = not self._mute_blink_state
                self.display.set_icon("AlarmOn", self._mute_blink_state)
            else:
                self.display.set_icon("AlarmOn", self.bell_manager.is_day_active(now))

            # Vykreslení HH:MM
            if self.blink_colon:
                self._colon_state = not self._colon_state
            else:
                self._colon_state = True
            self.display.show_time(now[3], now[4], show_colon=self._colon_state)

            # Periodické zobrazení české zkratky dne (Po, Út, St, Čt, Pá, So, Ne)
            now_ms = time.ticks_ms()
            if self.day_text_interval > 0 and not self.display._scroll_lock:
                if time.ticks_diff(now_ms, self._last_day_notice_ms) >= self.day_text_interval * 1000:
                    self._last_day_notice_ms = now_ms
                    uasyncio.create_task(
                        self.display.show_notice(DAY_ABBR_CZ[wday], self.day_text_duration)
                    )

            if time.ticks_diff(now_ms, last_brightness_ms) >= 3000:
                last_brightness_ms = now_ms
                self.display.update_auto_brightness()

            await uasyncio.sleep_ms(500)

    async def network_loop(self):
        """Spravuje Wi-Fi, periodické NTP a Home Assistant MQTT bez blokování hodin."""
        wifi_enabled = self.cfg.get("wifi", {}).get("enabled", False)
        if not wifi_enabled:
            return

        ntp_interval_ms = int(self.cfg.get("ntp", {}).get("sync_interval_min", 360)) * 60 * 1000
        mqtt_pub_ms = int(self.cfg.get("mqtt", {}).get("publish_interval_sec", 30)) * 1000
        last_ntp_ms = None
        last_pub_ms = None
        last_reconnect_ms = None

        while True:
            now_ms = time.ticks_ms()
            if not self.net.is_connected():
                if last_reconnect_ms is None or time.ticks_diff(now_ms, last_reconnect_ms) >= 30000:
                    last_reconnect_ms = now_ms
                    await self.net.connect_wifi(timeout_sec=10)

            if self.net.is_connected():
                if last_ntp_ms is None or time.ticks_diff(now_ms, last_ntp_ms) >= ntp_interval_ms:
                    if self.net.sync_ntp():
                        last_ntp_ms = now_ms

                if self.mqtt.is_enabled():
                    if not self.mqtt.connected:
                        self.mqtt.connect()
                    self.mqtt.check_messages()
                    if last_pub_ms is None or time.ticks_diff(now_ms, last_pub_ms) >= mqtt_pub_ms:
                        last_pub_ms = now_ms
                        self.mqtt.publish_state()

            await uasyncio.sleep_ms(250)

    async def run(self):
        # Multiplexování displeje běží samostatně na druhém jádru RP2040
        _thread.start_new_thread(self.display.run_loop, ())
        await uasyncio.gather(
            self.buttons.poll_loop(),
            self.clock_and_bell_loop(),
            self.network_loop(),
        )


def main():
    app = SchoolClockApp()
    try:
        uasyncio.run(app.run())
    finally:
        app.buzzer.off()
        app.display.stop()


if __name__ == "__main__":
    main()
