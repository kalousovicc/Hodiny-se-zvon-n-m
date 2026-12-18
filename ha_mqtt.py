"""Integrace školních hodin se zvoněním do Home Assistant přes MQTT (vč. Autodiscovery)."""

import ujson

try:
    from umqtt.simple import MQTTClient
except ImportError:
    MQTTClient = None


class HomeAssistantMQTT:
    """Publikuje stav hodin do Home Assistant a přijímá příkazy i nový JSON rozvrh."""

    def __init__(self, mqtt_cfg, bell_manager, rtc, net_service, callbacks):
        self.cfg = mqtt_cfg or {}
        self.bell_manager = bell_manager
        self.rtc = rtc
        self.net = net_service
        self.callbacks = callbacks
        self.client = None
        self.connected = False
        self.base = self.cfg.get("base_topic", "skolni_hodiny").rstrip("/")
        self.discovery_prefix = self.cfg.get("discovery_prefix", "homeassistant").rstrip("/")
        self.client_id = self.cfg.get("client_id", "pico_skolni_hodiny")

    def is_enabled(self):
        return bool(self.cfg.get("enabled", False)) and MQTTClient is not None

    def _topic(self, suffix):
        return "{}/{}".format(self.base, suffix)

    def _on_message(self, topic_bytes, msg_bytes):
        topic = topic_bytes.decode()
        payload = msg_bytes.decode().strip()
        print("MQTT zprava:", topic, payload[:80])

        if topic == self._topic("mute_today/set"):
            muted = payload.upper() in ("ON", "TRUE", "1")
            self.callbacks["set_muted_today"](muted)
        elif topic == self._topic("enabled/set"):
            enabled = payload.upper() in ("ON", "TRUE", "1")
            self.bell_manager.set_global_enabled(enabled)
            self.publish_state()
        elif topic == self._topic("ring_test/press"):
            pattern = payload if payload in self.bell_manager.schedule["patterns"] else "prestavka"
            self.callbacks["ring_test"](pattern)
        elif topic == self._topic("ntp_sync/press"):
            self.callbacks["sync_ntp"]()
        elif topic == self._topic("schedule/set"):
            try:
                new_sched = ujson.loads(payload)
                self.bell_manager.save_schedule(new_sched)
                self.publish_state()
                self.callbacks["notify_schedule_updated"]()
            except Exception as exc:
                print("Neplatny JSON rozvrh z MQTT:", exc)

    def connect(self):
        """Připojí se k MQTT brokeru, přihlásí odběr příkazů a odešle Discovery."""
        if not self.is_enabled():
            if self.cfg.get("enabled", False) and MQTTClient is None:
                print("Knihovna umqtt.simple neni nainstalovana; MQTT vypnuto.")
            return False
        if not self.net.is_connected():
            return False

        broker = self.cfg.get("broker", "")
        if not broker:
            return False

        user = self.cfg.get("user") or None
        password = self.cfg.get("password") or None
        port = int(self.cfg.get("port", 1883))

        try:
            self.client = MQTTClient(
                self.client_id,
                broker,
                port=port,
                user=user,
                password=password,
                keepalive=60,
            )
            self.client.set_last_will(self._topic("availability"), "offline", retain=True)
            self.client.set_callback(self._on_message)
            self.client.connect()
            self.connected = True

            self.client.subscribe(self._topic("mute_today/set"))
            self.client.subscribe(self._topic("enabled/set"))
            self.client.subscribe(self._topic("ring_test/press"))
            self.client.subscribe(self._topic("ntp_sync/press"))
            self.client.subscribe(self._topic("schedule/set"))

            self.client.publish(self._topic("availability"), "online", retain=True)
            self.publish_discovery()
            self.publish_state()
            print("MQTT pripojeno k brokeru:", broker)
            return True
        except Exception as exc:
            print("Chyba pripojeni MQTT:", exc)
            self.connected = False
            self.client = None
            return False

    def check_messages(self):
        """Zpracuje příchozí MQTT zprávy (neblokující)."""
        if not self.connected or self.client is None:
            return
        try:
            self.client.check_msg()
        except Exception as exc:
            print("MQTT spojeni preruseno:", exc)
            self.connected = False
            self.client = None

    def _device_info(self):
        return {
            "identifiers": [self.client_id],
            "name": "Skolni hodiny se zvonenim",
            "manufacturer": "Waveshare / Raspberry Pi Pico W",
            "model": "Pico-Clock-Green",
        }

    def publish_discovery(self):
        """Odešle Home Assistant MQTT Discovery konfiguraci entit."""
        if not self.connected or self.client is None:
            return

        avail = self._topic("availability")
        dev = self._device_info()

        entities = [
            (
                "switch",
                "mute_today",
                {
                    "name": "Zvoneni dnes vypnuto",
                    "unique_id": self.client_id + "_mute_today",
                    "state_topic": self._topic("state"),
                    "value_template": "{{ 'ON' if value_json.muted_today else 'OFF' }}",
                    "command_topic": self._topic("mute_today/set"),
                    "payload_on": "ON",
                    "payload_off": "OFF",
                    "icon": "mdi:bell-off",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
            (
                "switch",
                "enabled",
                {
                    "name": "Zvoneni povoleno",
                    "unique_id": self.client_id + "_enabled",
                    "state_topic": self._topic("state"),
                    "value_template": "{{ 'ON' if value_json.enabled else 'OFF' }}",
                    "command_topic": self._topic("enabled/set"),
                    "payload_on": "ON",
                    "payload_off": "OFF",
                    "icon": "mdi:bell-ring",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
            (
                "button",
                "ring_hodina",
                {
                    "name": "Test zvoneni (hodina)",
                    "unique_id": self.client_id + "_ring_hodina",
                    "command_topic": self._topic("ring_test/press"),
                    "payload_press": "hodina",
                    "icon": "mdi:school",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
            (
                "button",
                "ring_prestavka",
                {
                    "name": "Test zvoneni (prestavka)",
                    "unique_id": self.client_id + "_ring_prestavka",
                    "command_topic": self._topic("ring_test/press"),
                    "payload_press": "prestavka",
                    "icon": "mdi:coffee",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
            (
                "button",
                "ntp_sync",
                {
                    "name": "Synchronizovat cas (NTP)",
                    "unique_id": self.client_id + "_ntp_sync",
                    "command_topic": self._topic("ntp_sync/press"),
                    "payload_press": "SYNC",
                    "icon": "mdi:clock-check",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
            (
                "sensor",
                "next_bell",
                {
                    "name": "Pristi zvoneni",
                    "unique_id": self.client_id + "_next_bell",
                    "state_topic": self._topic("state"),
                    "value_template": "{{ value_json.next_bell }}",
                    "icon": "mdi:bell-outline",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
            (
                "sensor",
                "status",
                {
                    "name": "Stav zvoneni",
                    "unique_id": self.client_id + "_status",
                    "state_topic": self._topic("state"),
                    "value_template": "{{ value_json.status }}",
                    "icon": "mdi:information-outline",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
            (
                "sensor",
                "temperature",
                {
                    "name": "Teplota RTC",
                    "unique_id": self.client_id + "_temp",
                    "state_topic": self._topic("state"),
                    "value_template": "{{ value_json.temperature }}",
                    "unit_of_measurement": "°C",
                    "device_class": "temperature",
                    "availability_topic": avail,
                    "device": dev,
                },
            ),
        ]

        for comp, obj_id, cfg in entities:
            disc_topic = "{}/{}/{}/{}/config".format(
                self.discovery_prefix, comp, self.client_id, obj_id
            )
            self.client.publish(disc_topic, ujson.dumps(cfg), retain=True)

    def publish_state(self):
        """Odešle aktuální stav hodin a zvonění do MQTT."""
        if not self.connected or self.client is None:
            return
        try:
            now = self.rtc.get_time()
            nxt = self.bell_manager.get_next_bell(now)
            next_str = "{} ({})".format(nxt["time"], nxt["pattern"]) if nxt else "Zadne"
            payload = {
                "time": "{:02d}:{:02d}:{:02d}".format(now[3], now[4], now[5]),
                "date": "{:04d}-{:02d}-{:02d}".format(now[0], now[1], now[2]),
                "enabled": self.bell_manager.schedule["enabled"],
                "muted_today": self.bell_manager.muted_today,
                "day_active": self.bell_manager.is_day_active(now),
                "next_bell": next_str,
                "status": self.bell_manager.get_status_text(now),
                "temperature": round(self.rtc.get_temperature(), 2),
                "bells_count": len(self.bell_manager.schedule["bells"]),
            }
            self.client.publish(self._topic("state"), ujson.dumps(payload), retain=True)
            self.client.publish(
                self._topic("schedule/state"),
                ujson.dumps(self.bell_manager.schedule),
                retain=True,
            )
        except Exception as exc:
            print("Chyba publikace MQTT stavu:", exc)
            self.connected = False
            self.client = None
