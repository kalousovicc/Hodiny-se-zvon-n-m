"""Wi-Fi připojení a synchronizace času přes NTP s převodem na CET/CEST (Pico W)."""

import network
import ntptime
import uasyncio
from time_utils import utc_to_cet_cest


class NetworkService:
    """Spravuje Wi-Fi rozhraní a periodickou synchronizaci RTC DS3231 přes NTP."""

    def __init__(self, wifi_cfg, ntp_cfg, rtc_ds3231):
        self.wifi_cfg = wifi_cfg or {}
        self.ntp_cfg = ntp_cfg or {}
        self.rtc = rtc_ds3231
        self.wlan = None
        self.ip_address = ""

        if self.wifi_cfg.get("enabled", False):
            self.wlan = network.WLAN(network.STA_IF)
            hostname = self.wifi_cfg.get("hostname", "")
            if hostname and hasattr(network, "hostname"):
                try:
                    network.hostname(hostname)
                except Exception:
                    pass

    def is_connected(self):
        return self.wlan is not None and self.wlan.isconnected()

    async def connect_wifi(self, timeout_sec=15):
        """Neblokujícím způsobem připojí Pico W k Wi-Fi síti."""
        if not self.wifi_cfg.get("enabled", False) or self.wlan is None:
            return False
        if self.wlan.isconnected():
            self.ip_address = self.wlan.ifconfig()[0]
            return True

        ssid = self.wifi_cfg.get("ssid", "")
        password = self.wifi_cfg.get("password", "")
        if not ssid:
            return False

        print("Pripojuji se k Wi-Fi:", ssid)
        self.wlan.active(True)
        # Vypneme úsporný režim Wi-Fi čipu pro stabilnější MQTT spojení
        try:
            self.wlan.config(pm=0xA11140)
        except Exception:
            pass
        self.wlan.connect(ssid, password)

        for _ in range(timeout_sec * 2):
            if self.wlan.isconnected():
                self.ip_address = self.wlan.ifconfig()[0]
                print("Wi-Fi pripojeno, IP:", self.ip_address)
                return True
            if self.wlan.status() < 0:
                break
            await uasyncio.sleep_ms(500)

        print("Wi-Fi pripojeni se nezdarilo (status:", self.wlan.status(), ")")
        return False

    def sync_ntp(self):
        """Stáhne UTC čas z NTP serveru a uloží CET/CEST do DS3231 i RP2040 RTC."""
        if not self.ntp_cfg.get("enabled", False) or not self.is_connected():
            return False

        server = self.ntp_cfg.get("server", "pool.ntp.org")
        use_dst = bool(self.ntp_cfg.get("dst_eu_cet", True))
        try:
            ntptime.host = server
            utc_epoch = ntptime.time()
            local_tuple = utc_to_cet_cest(utc_epoch, use_dst=use_dst)
            self.rtc.save_time(local_tuple)
            self.rtc.sync_system_rtc()
            print("NTP synchronizace uspesna:", local_tuple)
            return True
        except Exception as exc:
            print("Chyba NTP synchronizace:", exc)
            return False
