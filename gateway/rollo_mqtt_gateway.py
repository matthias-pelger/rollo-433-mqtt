#!/usr/bin/env python3
"""
Rollo MQTT Gateway (Raspberry Pi)  -  Arduino Nano + CC1101 <-> MQTT

DE: Verbindet den Nano (USB seriell) mit einem MQTT-Broker: Befehle per MQTT senden, Handsender-Befehle
    melden, die Position der Rollos aus der Laufzeit berechnen, Zielpositionen anfahren, optional
    Home-Assistant-Discovery. Dokumentation: docs/de/gateway.md und docs/de/mqtt.md
EN: Bridges the Nano (USB serial) to an MQTT broker: send commands via MQTT, publish handheld remote
    commands, calculate the shutter position from the runtime, drive to target positions, optional
    Home Assistant discovery. Documentation: docs/en/gateway.md and docs/en/mqtt.md

Topics (base "rollo", <ch> = 0..15, 0 = all shutters / alle Rollos):
  rollo/<ch>/set            in   up | stop | down (also: open, close)
  rollo/<ch>/position/set   in   target position 0..100 (percent open)
  rollo/<ch>/position       out  calculated position 0..100 (retained)
  rollo/<ch>/state          out  opening | closing | stopped | open | closed (retained)
  rollo/<ch>/remote         out  command from the handheld remote
  rollo/<ch>/last           out  JSON of the last command {"command", "source", "time"[, "via_channel"]}
  rollo/foreign             out  signals of other remote IDs (only with ROLLO_REMOTE_ID)
  rollo/error               out  JSON {"code", "error", ...}; "code" does not depend on the language
  rollo/status              out  online | offline (last will)

Configuration / Konfiguration: config file or environment variables (gateway/rollo-gateway.conf.example),
language of the messages / Sprache der Meldungen: ROLLO_LANGUAGE (de, en, ...), default de.
Requirements / Voraussetzungen: python3-serial, python3-paho-mqtt; user in group "dialout".
"""

import argparse
import json
import os
import queue
import re
import signal
import sys
import threading
import time

import serial
import paho.mqtt.client as mqtt

ALLOWED_COMMANDS = {"up", "stop", "down"}
ALIASES = {"open": "up", "close": "down", "hoch": "up", "runter": "down"}
CODE_NAMES = {0x11: "up", 0x55: "stop", 0x33: "down"}
FOLLOWUP_CODES = {0x1E, 0x3C}     # sendet der Handsender nach hoch/runter automatisch hinterher: kein eigener Befehl
DIRECTION = {"up": 1, "down": -1, "stop": 0}
TICK = 0.05                                              # Takt der Positionsberechnung in Sekunden
RX_RE = re.compile(r"^RX (0x[0-9A-Fa-f]+) (\d+) (0x[0-9A-Fa-f]+)$")
# Antwort des Nano auf einen Befehl: "OK" oder "ERR: ..." (aeltere Firmware: "Fehler...")
REPLY_ERROR_PREFIXES = ("ERR:", "Fehler")

# Meldungstexte aus i18n/*.json (Schluessel "gw.*"); neue Texte und Sprachen: docs/TRANSLATING.md
# >>> BEGIN GENERATED TEXTS (tools/i18n.py) - do not edit by hand >>>
TEXTS = {
    'de': {
        'gw.channel.all': "Alle Rollos",
        'gw.channel.n': "Rollo {n}",
        'gw.err.invalid_command': "ungültiger Kanal/Befehl",
        'gw.err.invalid_position': "Zielposition muss 0..100 sein",
        'gw.err.nano_not_connected': "Nano nicht verbunden",
        'gw.err.no_reply': "keine Antwort vom Nano",
        'gw.err.position_unavailable': "Position für diesen Kanal nicht verfügbar",
        'gw.err.position_unknown': "Position unbekannt - einmal ganz öffnen oder schließen",
        'gw.err.write_error': "Schreibfehler: {error}",
        'gw.exit.config_unreadable': "Konfigurationsdatei {path} nicht lesbar: {error}",
        'gw.exit.invalid_value': "Ungültiger Wert für {name}: {value}",
        'gw.exit.unknown_language': "Unbekannte Sprache {language} (verfügbar: {available})",
        'gw.ha.device_name': "Rollo-Gateway",
        'gw.help.channel': "Kanal für Home Assistant, mehrfach möglich, z.B. --channel 1=Wohnzimmer (Konfigdatei: ROLLO_CHANNELS, durch ; getrennt; Standard: {default})",
        'gw.help.config': "Konfigurationsdatei (KEY=VALUE), siehe rollo-gateway.conf.example",
        'gw.help.description': "MQTT-Gateway für den Rollo-Nano (CC1101). Standardwerte kommen aus Umgebungsvariablen bzw. der Konfigdatei.",
        'gw.help.group_channels': "Einzelkanäle, die Kanal 0 (alle) mitbekommen, kommagetrennt; leer = aus (Standard: 1,2)",
        'gw.help.ha_off': "Home-Assistant-Autodiscovery abschalten",
        'gw.help.ha_on': "Home-Assistant-Autodiscovery einschalten",
        'gw.help.language': "Sprache der Meldungen (de, en, ...), Konfigdatei: ROLLO_LANGUAGE (Standard: de)",
        'gw.help.metavar_file': "DATEI",
        'gw.help.mqtt_password': "besser über MQTT_PASSWORD in der Konfigdatei setzen (Kommandozeilen sind für andere Benutzer sichtbar)",
        'gw.help.position_interval': "Mindestabstand der Positionsmeldungen während der Fahrt in Sekunden",
        'gw.help.position_tolerance': "Ziel gilt als erreicht, wenn die Position höchstens so viele Prozent abweicht",
        'gw.help.remote_id': "ID des eigenen Handsenders (z.B. 1234567). Signale anderer IDs gehen nur nach <basis>/foreign",
        'gw.help.reply_timeout': "Wartezeit auf die Quittung des Nano in Sekunden",
        'gw.help.runtime_down': "Laufzeit 100 % -> 0 % (schließen) in Sekunden; gemeinsam oder je Kanal",
        'gw.help.runtime_up': "Laufzeit 0 % -> 100 % (öffnen) in Sekunden; gemeinsam (28) oder je Kanal (1=28,2=31)",
        'gw.help.serial_port': "serielle Schnittstelle, besser ein fester Name aus /dev/serial/by-id/",
        'gw.help.startup_delay': "Wartezeit nach dem Öffnen des Ports (Nano-Neustart)",
        'gw.help.stop_lead': "Stop-Befehl so viele Sekunden früher auslösen (Feinabstimmung, Standard 0.03). Fährt das Rollo bei Zielpositionen immer zu weit, Wert erhöhen; stoppt es zu früh, verringern (auch negativ möglich)",
        'gw.help.verbose': "alle Zeilen des Nano protokollieren",
        'gw.log.command_result': "Befehl Kanal {channel} {command} ({source}) -> {result}",
        'gw.log.foreign_remote': "Fremder Handsender {id}: Kanal {channel} {command}",
        'gw.log.invalid_command': "Ungültiger Befehl: {topic} = {payload}",
        'gw.log.invalid_position': "Ungültige Zielposition: {topic} = {payload}",
        'gw.log.mqtt_connected': "MQTT verbunden mit {host}:{port}",
        'gw.log.mqtt_disconnected': "MQTT-Verbindung getrennt (automatischer Neuaufbau)",
        'gw.log.mqtt_refused': "MQTT-Verbindung abgelehnt: {reason}",
        'gw.log.nano_line': "Nano: {line}",
        'gw.log.position_restored': "Position Kanal {channel} aus gespeichertem Wert wiederhergestellt: {position} %",
        'gw.log.remote': "Handsender: Kanal {channel} {command}",
        'gw.log.remote_followup': "Handsender Kanal {channel}: Folgecode {code} ignoriert",
        'gw.log.serial_error': "Serieller Fehler: {error}",
        'gw.log.serial_open': "Serielle Schnittstelle {port} geöffnet, warte auf Nano ...",
        'gw.log.serial_unavailable': "Serielle Schnittstelle {port} nicht verfügbar: {error}",
        'gw.log.shutter_runtimes': "Rollo Kanal {channel}: Laufzeit auf {up} s, zu {down} s",
        'gw.log.started': "Gateway gestartet",
        'gw.log.stopped': "Gateway beendet",
    },
    'en': {
        'gw.channel.all': "All shutters",
        'gw.channel.n': "Shutter {n}",
        'gw.err.invalid_command': "invalid channel/command",
        'gw.err.invalid_position': "target position must be 0..100",
        'gw.err.nano_not_connected': "Nano not connected",
        'gw.err.no_reply': "no reply from the Nano",
        'gw.err.position_unavailable': "position not available for this channel",
        'gw.err.position_unknown': "position unknown - drive the shutter fully open or closed once",
        'gw.err.write_error': "Write error: {error}",
        'gw.exit.config_unreadable': "Configuration file {path} not readable: {error}",
        'gw.exit.invalid_value': "Invalid value for {name}: {value}",
        'gw.exit.unknown_language': "Unknown language {language} (available: {available})",
        'gw.ha.device_name': "Shutter gateway",
        'gw.help.channel': "channel for Home Assistant, may be repeated, e.g. --channel 1=Living room (config file: ROLLO_CHANNELS, separated by ;, default: {default})",
        'gw.help.config': "configuration file (KEY=VALUE), see rollo-gateway.conf.example",
        'gw.help.description': "MQTT gateway for the shutter Nano (CC1101). Defaults come from environment variables or the config file.",
        'gw.help.group_channels': "single channels that follow channel 0 (all), comma separated; empty = off (default: 1,2)",
        'gw.help.ha_off': "disable Home Assistant autodiscovery",
        'gw.help.ha_on': "enable Home Assistant autodiscovery",
        'gw.help.language': "language of messages (de, en, ...), config file: ROLLO_LANGUAGE (default: de)",
        'gw.help.metavar_file': "FILE",
        'gw.help.mqtt_password': "better set via MQTT_PASSWORD in the config file (command lines are visible to other users)",
        'gw.help.position_interval': "minimum interval between position reports while moving, in seconds",
        'gw.help.position_tolerance': "target counts as reached if the position deviates by at most this many percent",
        'gw.help.remote_id': "ID of your own handheld remote (e.g. 1234567). Signals from other IDs go to <base>/foreign only",
        'gw.help.reply_timeout': "time to wait for the Nano's acknowledgement, in seconds",
        'gw.help.runtime_down': "runtime 100 % -> 0 % (closing) in seconds; common or per channel",
        'gw.help.runtime_up': "runtime 0 % -> 100 % (opening) in seconds; common (28) or per channel (1=28,2=31)",
        'gw.help.serial_port': "serial port, preferably a fixed name from /dev/serial/by-id/",
        'gw.help.startup_delay': "wait time after opening the port (the Nano restarts)",
        'gw.help.stop_lead': "send the stop command this many seconds earlier (fine tuning, default 0.03). If the shutter always overshoots target positions, increase the value; if it stops too early, decrease it (negative values are allowed)",
        'gw.help.verbose': "log all lines from the Nano",
        'gw.log.command_result': "Command channel {channel} {command} ({source}) -> {result}",
        'gw.log.foreign_remote': "Foreign handheld remote {id}: channel {channel} {command}",
        'gw.log.invalid_command': "Invalid command: {topic} = {payload}",
        'gw.log.invalid_position': "Invalid target position: {topic} = {payload}",
        'gw.log.mqtt_connected': "MQTT connected to {host}:{port}",
        'gw.log.mqtt_disconnected': "MQTT connection lost (reconnecting automatically)",
        'gw.log.mqtt_refused': "MQTT connection refused: {reason}",
        'gw.log.nano_line': "Nano: {line}",
        'gw.log.position_restored': "Position of channel {channel} restored from the stored value: {position} %",
        'gw.log.remote': "Handheld remote: channel {channel} {command}",
        'gw.log.remote_followup': "Remote channel {channel}: follow-up code {code} ignored",
        'gw.log.serial_error': "Serial error: {error}",
        'gw.log.serial_open': "Serial port {port} opened, waiting for the Nano ...",
        'gw.log.serial_unavailable': "Serial port {port} not available: {error}",
        'gw.log.shutter_runtimes': "Shutter channel {channel}: runtime up {up} s, down {down} s",
        'gw.log.started': "Gateway started",
        'gw.log.stopped': "Gateway stopped",
    },
}
# <<< END GENERATED TEXTS <<<

LANG = "de"


def t(key, **kw):
    """Meldungstext in der gewaehlten Sprache (Rueckfall: en, de); Platzhalter {name} ueber kw."""
    for lang in (LANG, "en", "de"):
        text = TEXTS.get(lang, {}).get(key)
        if text is not None:
            break
    else:
        text = key
    return text.format(**kw) if kw else text


def h(key, **kw):
    """Hilfetext fuer argparse ('%' wird verdoppelt)."""
    return t(key, **kw).replace("%", "%%")


class Shutter:
    """Positionsmodell eines Rollos. Position in Prozent: 0 = geschlossen, 100 = offen."""

    def __init__(self, ch, t_up, t_down):
        self.ch = ch
        self.t_up = t_up              # Laufzeit 0 % -> 100 % in Sekunden
        self.t_down = t_down          # Laufzeit 100 % -> 0 % in Sekunden
        self.pos = None               # Position im Stillstand (None = unbekannt)
        self.dir = 0                  # +1 faehrt auf, -1 faehrt zu, 0 steht
        self.pos0 = None              # Position beim Start der Fahrt (None = unbekannt)
        self.t0 = 0.0                 # Startzeit der Fahrt (time.monotonic)
        self.target = None            # Zielposition (nur Zwischenwerte 1..99) oder None
        self.stop_sent = False
        self.retry_after = 0.0
        self.last_pub_val = None
        self.last_pub_t = 0.0
        self.last_state = None

    def position_at(self, t):
        """Berechnete Position zum Zeitpunkt t (None, wenn unbekannt)."""
        if self.dir == 0:
            return self.pos
        elapsed = max(0.0, t - self.t0)
        if self.pos0 is None:                      # Startposition unbekannt: nur das Fahrtende ist bekannt
            if self.dir > 0 and elapsed >= self.t_up:
                return 100.0
            if self.dir < 0 and elapsed >= self.t_down:
                return 0.0
            return None
        speed = 100.0 / (self.t_up if self.dir > 0 else self.t_down)
        return max(0.0, min(100.0, self.pos0 + self.dir * speed * elapsed))

    def state(self, p):
        if self.dir > 0:
            return "opening"
        if self.dir < 0:
            return "closing"
        if p is not None and p >= 99.5:
            return "open"
        if p is not None and p <= 0.5:
            return "closed"
        return "stopped"


def log(msg):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def parse_times(spec):
    """'30' -> (30.0, {});  '28,2=31' -> (28.0, {2: 31.0});  '1=28,2=31' -> (None, {1: 28.0, 2: 31.0})"""
    default, per = None, {}
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            ch, _, val = part.partition("=")
            per[int(ch)] = float(val)
        else:
            default = float(part)
    return default, per


def normalize_id(text):
    t = text.strip().lower()
    if t.startswith("0x"):
        t = t[2:]
    return t.upper().zfill(7)


class Gateway:
    def __init__(self, args):
        self.a = args
        self.base = args.base_topic.strip("/")
        self.status_topic = f"{self.base}/status"
        self.set_re = re.compile(re.escape(self.base) + r"/(\d{1,2})/set")
        self.posset_re = re.compile(re.escape(self.base) + r"/(\d{1,2})/position/set")
        self.pos_re = re.compile(re.escape(self.base) + r"/(\d{1,2})/position")
        self.remote_id = normalize_id(args.remote_id) if args.remote_id else None

        self.group = []
        for part in (args.group_channels or "").split(","):
            if part.strip():
                self.group.append(int(part))

        self.channels = []
        defaults = [f"0={t('gw.channel.all')}"] + [f"{n}={t('gw.channel.n', n=n)}" for n in (1, 2)]
        for item in args.channel or defaults:
            num, _, name = item.partition("=")
            self.channels.append((int(num), name or (t("gw.channel.all") if int(num) == 0 else t("gw.channel.n", n=num))))

        self.ser = None
        self.tx_lock = threading.Lock()
        self.replies = queue.Queue()
        self.cmd_queue = queue.PriorityQueue()           # (Prioritaet, Nr, Auftrag); Stop hat Prioritaet 0
        self.seq = 0
        self.lock = threading.RLock()                    # schuetzt das Positionsmodell
        self.stop_event = threading.Event()

        up_default, up_per = parse_times(args.runtime_up)
        down_default, down_per = parse_times(args.runtime_down)
        self.shutters = {}
        for ch in self.group:
            self.shutters[ch] = Shutter(ch, up_per.get(ch, up_default or 30.0), down_per.get(ch, down_default or 30.0))
        self.agg_last_val = None
        self.agg_last_state = None
        self.mqtt_connected = False

        self.mqtt = self._make_mqtt()

    # ------------------------------------------------------------------ MQTT
    def _make_mqtt(self):
        try:                                            # paho-mqtt 2.x
            c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.a.client_id)
        except AttributeError:                          # paho-mqtt 1.x
            c = mqtt.Client(client_id=self.a.client_id)
        if self.a.mqtt_user:
            c.username_pw_set(self.a.mqtt_user, self.a.mqtt_password)
        c.will_set(self.status_topic, "offline", qos=1, retain=True)
        c.reconnect_delay_set(1, 30)
        c.on_connect = self.on_connect
        c.on_disconnect = self.on_disconnect
        c.on_message = self.on_message
        return c

    def pub(self, topic, payload, retain=False, qos=0):
        self.mqtt.publish(topic, payload, qos=qos, retain=retain)

    def on_connect(self, client, userdata, flags, rc, properties=None):
        failed = rc.is_failure if hasattr(rc, "is_failure") else (rc != 0)
        if failed:
            log(t("gw.log.mqtt_refused", reason=rc))
            return
        log(t("gw.log.mqtt_connected", host=self.a.mqtt_host, port=self.a.mqtt_port))
        self.mqtt_connected = True
        client.subscribe([(f"{self.base}/+/set", 1), (f"{self.base}/+/position/set", 1),
                          (f"{self.base}/+/position", 0), ("homeassistant/status", 0)])
        self.publish_availability()
        self.publish_discovery()

    def on_disconnect(self, client, userdata, *args):
        self.mqtt_connected = False
        log(t("gw.log.mqtt_disconnected"))

    def on_message(self, client, userdata, msg):
        payload = msg.payload.decode("utf-8", "replace").strip()
        if msg.topic == "homeassistant/status":
            if payload == "online":
                self.publish_discovery()
            return

        m = self.pos_re.fullmatch(msg.topic)              # gespeicherte Position nach dem Start wieder einlesen
        if m:
            self.restore_position(int(m.group(1)), payload, msg.retain)
            return
        if msg.retain:                                    # gespeicherte Befehle nie ausfuehren
            return

        m = self.set_re.fullmatch(msg.topic)
        if m:
            ch = int(m.group(1))
            cmd = ALIASES.get(payload.lower(), payload.lower())
            if ch > 15 or cmd not in ALLOWED_COMMANDS:
                log(t("gw.log.invalid_command", topic=msg.topic, payload=cmd))
                self.pub(f"{self.base}/error", self.error_json("invalid_command", t("gw.err.invalid_command"), topic=msg.topic, payload=cmd))
                return
            self.enqueue({"ch": ch, "cmd": cmd, "members": self.members_for(ch), "target": None, "src": "mqtt"},
                         prio=0 if cmd == "stop" else 1)
            return

        m = self.posset_re.fullmatch(msg.topic)
        if m:
            ch = int(m.group(1))
            try:
                target = float(payload)
                if not 0 <= target <= 100:
                    raise ValueError
            except ValueError:
                log(t("gw.log.invalid_position", topic=msg.topic, payload=payload))
                self.pub(f"{self.base}/error", self.error_json("invalid_position", t("gw.err.invalid_position"), topic=msg.topic, payload=payload))
                return
            self.queue_position(ch, target)

    @staticmethod
    def error_json(code, text, **extra):
        """Fehlermeldung fuer <basis>/error: "code" ist sprachunabhaengig, "error" der Text in der gewaehlten Sprache."""
        data = {"code": code, "error": text}
        data.update(extra)
        return json.dumps(data, ensure_ascii=False)

    def publish_availability(self):
        online = self.ser is not None
        self.pub(self.status_topic, "online" if online else "offline", retain=True, qos=1)

    def publish_discovery(self):
        if not self.a.ha_discovery:
            return
        for ch, name in self.channels:
            cfg = {
                "name": name,
                "unique_id": f"rollo_gw_{ch}",
                "device_class": "shutter",
                "command_topic": f"{self.base}/{ch}/set",
                "payload_open": "up",
                "payload_close": "down",
                "payload_stop": "stop",
                "state_topic": f"{self.base}/{ch}/state",
                "state_opening": "opening",
                "state_closing": "closing",
                "state_stopped": "stopped",
                "state_open": "open",
                "state_closed": "closed",
                "optimistic": False,
                "availability_topic": self.status_topic,
                "device": {
                    "identifiers": ["rollo_gateway"],
                    "name": t("gw.ha.device_name"),
                    "manufacturer": "DIY",
                    "model": "Arduino Nano + CC1101",
                },
            }
            if self.shutters and (ch == 0 or ch in self.shutters):
                cfg["position_topic"] = f"{self.base}/{ch}/position"
                cfg["set_position_topic"] = f"{self.base}/{ch}/position/set"
                cfg["position_open"] = 100
                cfg["position_closed"] = 0
            else:
                cfg["optimistic"] = True                # ohne Positionsmodell: kein Feedback, Tasten immer bedienbar
            self.pub(f"homeassistant/cover/rollo_gw_{ch}/config", json.dumps(cfg, ensure_ascii=False), retain=True, qos=1)

    # ------------------------------------------------------- Positionsmodell
    def members_for(self, ch):
        """Rollos, auf die sich ein Befehl auf Funkkanal ch auswirkt."""
        if ch == 0:
            return list(self.group)
        return [ch] if ch in self.shutters else []

    def enqueue(self, item, prio=1):
        self.seq += 1
        self.cmd_queue.put((prio, self.seq, item))

    def restore_position(self, ch, payload, retained):
        sh = self.shutters.get(ch)
        if not retained or sh is None:
            return
        with self.lock:
            if sh.pos is not None or sh.dir != 0:
                return
            try:
                sh.pos = max(0.0, min(100.0, float(payload)))
            except ValueError:
                return
            log(t("gw.log.position_restored", channel=ch, position=f"{sh.pos:.0f}"))
            self.publish_shutter(sh, force=True)

    def publish_shutter(self, sh, force=False, now=None):
        now = now if now is not None else time.monotonic()
        p = sh.position_at(now)
        state = sh.state(p)
        if state != sh.last_state:
            sh.last_state = state
            self.pub(f"{self.base}/{sh.ch}/state", state, retain=True, qos=1)
        if p is not None:
            val = int(round(p))
            due = force or (val != sh.last_pub_val and (sh.dir == 0 or now - sh.last_pub_t >= self.a.position_interval))
            if due:
                sh.last_pub_val = val
                sh.last_pub_t = now
                self.pub(f"{self.base}/{sh.ch}/position", str(val), retain=True, qos=1)
        self.publish_aggregate(now, force)

    def publish_aggregate(self, now, force=False):
        """Kanal 0 (alle): Mittelwert der Positionen und gemeinsamer Zustand."""
        if not self.shutters:
            return
        shs = list(self.shutters.values())
        positions = [sh.position_at(now) for sh in shs]
        if any(sh.dir > 0 for sh in shs):
            state = "opening"
        elif any(sh.dir < 0 for sh in shs):
            state = "closing"
        elif all(p is not None and p >= 99.5 for p in positions):
            state = "open"
        elif all(p is not None and p <= 0.5 for p in positions):
            state = "closed"
        else:
            state = "stopped"
        if state != self.agg_last_state:
            self.agg_last_state = state
            self.pub(f"{self.base}/0/state", state, retain=True, qos=1)
        if all(p is not None for p in positions):
            val = int(round(sum(positions) / len(positions)))
            if force or val != self.agg_last_val:
                self.agg_last_val = val
                self.pub(f"{self.base}/0/position", str(val), retain=True, qos=1)

    def apply_command(self, members, cmd, t, keep_target=None):
        """Befehl ins Positionsmodell uebernehmen. t = Zeitpunkt (time.monotonic), zu dem der Befehl wirkt."""
        d = DIRECTION.get(cmd)
        if d is None:
            return
        with self.lock:
            for m in members:
                sh = self.shutters.get(m)
                if sh is None:
                    continue
                cur = sh.position_at(t)
                if d == 0:
                    if sh.dir != 0:
                        sh.pos = cur
                        sh.dir = 0
                        sh.pos0 = None
                    sh.target = None
                    sh.stop_sent = False
                else:
                    if sh.dir != d:
                        if sh.dir != 0:
                            sh.pos = cur
                        sh.pos0 = sh.pos
                        sh.dir = d
                        sh.t0 = t
                        sh.stop_sent = False
                    sh.target = keep_target
                self.publish_shutter(sh, force=True)

    def queue_position(self, ch, target):
        """Zielposition: entscheidet ueber up/down und plant den Stop (der Stop kommt aus ticker_loop)."""
        members = self.members_for(ch)
        if not members:
            self.pub(f"{self.base}/error", self.error_json("position_unavailable", t("gw.err.position_unavailable"), channel=ch))
            return
        now = time.monotonic()
        with self.lock:
            for m in members:
                sh = self.shutters[m]
                cur = sh.position_at(now)
                if target >= 100:
                    cmd, tgt = "up", None                      # immer senden: gleicht die Position am Anschlag ab
                elif target <= 0:
                    cmd, tgt = "down", None
                else:
                    if cur is None:
                        self.pub(f"{self.base}/error", self.error_json("position_unknown", t("gw.err.position_unknown"), channel=m))
                        continue
                    if abs(target - cur) <= self.a.position_tolerance:
                        if sh.dir != 0:
                            self.enqueue({"ch": m, "cmd": "stop", "members": [m], "target": None, "src": "mqtt"}, prio=0)
                        else:
                            self.publish_shutter(sh, force=True)
                        continue
                    d = 1 if target > cur else -1
                    if sh.dir == d:                            # faehrt schon in die richtige Richtung
                        sh.target = float(target)
                        sh.stop_sent = False
                        continue
                    cmd, tgt = ("up" if d > 0 else "down"), float(target)
                self.enqueue({"ch": m, "cmd": cmd, "members": [m], "target": tgt, "src": "mqtt"}, prio=1)

    def ticker_loop(self):
        while not self.stop_event.wait(TICK):
            now = time.monotonic()
            with self.lock:
                for sh in self.shutters.values():
                    if sh.dir == 0:
                        continue
                    p = sh.position_at(now)
                    if (not sh.stop_sent and p is not None
                            and ((sh.dir > 0 and p >= 100.0) or (sh.dir < 0 and p <= 0.0))):
                        sh.pos = 100.0 if sh.dir > 0 else 0.0      # Endanschlag erreicht: Position abgleichen
                        sh.dir = 0
                        sh.pos0 = None
                        sh.target = None
                        sh.stop_sent = False
                        self.publish_shutter(sh, force=True, now=now)
                        continue
                    if sh.target is not None and not sh.stop_sent and now >= sh.retry_after and p is not None:
                        ahead = sh.position_at(now + self.a.stop_lead)
                        if (sh.dir > 0 and ahead >= sh.target) or (sh.dir < 0 and ahead <= sh.target):
                            sh.stop_sent = True
                            self.enqueue({"ch": sh.ch, "cmd": "stop", "members": [sh.ch], "target": None, "src": "auto"}, prio=0)
                    self.publish_shutter(sh, now=now)

    def record(self, ch, cmd, source, via=None):
        info = {"command": cmd, "source": source, "time": now_iso()}
        if via is not None:
            info["via_channel"] = via
        self.pub(f"{self.base}/{ch}/last", json.dumps(info), retain=True, qos=1)

    def record_with_group(self, ch, cmd, source):
        """Kanal 0 steuert alle Rollos: Befehl auch auf den Einzelkanaelen melden."""
        self.record(ch, cmd, source)
        if ch == 0:
            for member in self.group:
                if source == "remote":
                    self.pub(f"{self.base}/{member}/remote", cmd, qos=1)
                self.record(member, cmd, source, via=0)

    # ------------------------------------------------------------ Handsender
    def handle_remote(self, rid, ch, code, t_rx=None):
        rid_s = f"{rid:07X}"
        if code in FOLLOWUP_CODES and (not self.remote_id or rid_s == self.remote_id):
            if self.a.verbose:
                log(t("gw.log.remote_followup", channel=ch, code=f"0x{code:02X}"))
            return
        name = CODE_NAMES.get(code, f"0x{code:02X}")
        info = {"id": rid_s, "channel": ch, "command": name, "code": f"0x{code:02X}", "time": now_iso()}
        if self.remote_id and rid_s != self.remote_id:
            log(t("gw.log.foreign_remote", id=rid_s, channel=ch, command=name))
            self.pub(f"{self.base}/foreign", json.dumps(info))
            return
        log(t("gw.log.remote", channel=ch, command=name))
        stamp = t_rx if t_rx is not None else time.monotonic()
        self.pub(f"{self.base}/{ch}/remote", name, qos=1)
        self.record_with_group(ch, name, "remote")
        self.apply_command(self.members_for(ch), name, stamp)

    # ----------------------------------------------------------------- Nano
    def handle_line(self, line, t_rx=None):
        if not line:
            return
        m = RX_RE.match(line)
        if m:
            self.handle_remote(int(m.group(1), 16), int(m.group(2)), int(m.group(3), 16), t_rx)
            return
        if line == "OK" or line.startswith(REPLY_ERROR_PREFIXES):
            self.replies.put(line)
            return
        if line.upper().startswith(("FEHLER", "ERROR")) or self.a.verbose:
            log(t("gw.log.nano_line", line=line))

    def serial_loop(self):
        while not self.stop_event.is_set():
            try:
                ser = serial.Serial(self.a.serial_port, self.a.baud, timeout=0.5)
            except (serial.SerialException, OSError) as exc:
                log(t("gw.log.serial_unavailable", port=self.a.serial_port, error=exc))
                self.stop_event.wait(5)
                continue
            log(t("gw.log.serial_open", port=self.a.serial_port))
            self.stop_event.wait(self.a.startup_delay)       # Nano startet beim Oeffnen neu
            try:
                ser.reset_input_buffer()
            except (serial.SerialException, OSError):
                pass
            self.ser = ser
            if self.mqtt_connected:
                self.publish_availability()
            buf = b""
            try:
                while not self.stop_event.is_set():
                    chunk = ser.read(1)                    # kehrt sofort zurueck, sobald ein Byte da ist
                    if not chunk:
                        continue
                    t_rx = time.monotonic()                # Zeitstempel unmittelbar beim Empfang
                    chunk += ser.read(ser.in_waiting)
                    buf += chunk
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        self.handle_line(raw.decode("utf-8", errors="replace").strip(), t_rx)
            except (serial.SerialException, OSError) as exc:
                log(t("gw.log.serial_error", error=exc))
            finally:
                self.ser = None
                try:
                    ser.close()
                except Exception:
                    pass
                if self.mqtt_connected:
                    self.publish_availability()
            self.stop_event.wait(3)

    def send_to_nano(self, ch, cmd):
        """Gibt (ok, Meldung, Sendezeitpunkt, Code) zurueck. Der Zeitpunkt (time.monotonic) wird unmittelbar
        vor dem Schreiben genommen: Start- und Stop-Befehl haben dieselbe Verzoegerung, die Fahrzeit stimmt."""
        with self.tx_lock:
            ser = self.ser
            if ser is None:
                return False, t("gw.err.nano_not_connected"), None, "nano_not_connected"
            while not self.replies.empty():
                try:
                    self.replies.get_nowait()
                except queue.Empty:
                    break
            try:
                t_write = time.monotonic()
                ser.write(f"{ch} {cmd}\n".encode("ascii"))
                ser.flush()
            except (serial.SerialException, OSError) as exc:
                return False, t("gw.err.write_error", error=exc), None, "write_error"
            try:
                line = self.replies.get(timeout=self.a.reply_timeout)
            except queue.Empty:
                return False, t("gw.err.no_reply"), None, "no_reply"
            return line == "OK", line, t_write, ("ok" if line == "OK" else "nano_error")

    def command_worker(self):
        while not self.stop_event.is_set():
            try:
                _prio, _seq, item = self.cmd_queue.get(timeout=1)
            except queue.Empty:
                continue
            ch, cmd = item["ch"], item["cmd"]
            ok, msg, t_write, code = self.send_to_nano(ch, cmd)
            log(t("gw.log.command_result", channel=ch, command=cmd, source=item["src"], result=msg))
            if ok:
                self.record_with_group(ch, cmd, item["src"])
                self.apply_command(item["members"], cmd, t_write, keep_target=item["target"])
            else:
                self.pub(f"{self.base}/error", self.error_json(code, msg, channel=ch, command=cmd))
                with self.lock:
                    for m in item["members"]:
                        sh = self.shutters.get(m)
                        if sh is None:
                            continue
                        if cmd == "stop":                          # Stop muss ankommen: nach kurzer Pause erneut versuchen
                            sh.stop_sent = False
                            sh.retry_after = time.monotonic() + 1.0
                        elif item["target"] is not None:
                            sh.target = None

    # ----------------------------------------------------------------- Start
    def run(self):
        threading.Thread(target=self.serial_loop, daemon=True).start()
        threading.Thread(target=self.command_worker, daemon=True).start()
        threading.Thread(target=self.ticker_loop, daemon=True).start()
        for ch, sh in sorted(self.shutters.items()):
            log(t("gw.log.shutter_runtimes", channel=ch, up=f"{sh.t_up:.1f}", down=f"{sh.t_down:.1f}"))
        self.mqtt.connect_async(self.a.mqtt_host, self.a.mqtt_port, keepalive=30)
        self.mqtt.loop_start()
        log(t("gw.log.started"))
        try:
            while not self.stop_event.is_set():
                self.stop_event.wait(1)
        finally:
            self.shutdown()

    def shutdown(self):
        self.stop_event.set()
        if self.mqtt_connected:
            self.pub(self.status_topic, "offline", retain=True, qos=1)
            time.sleep(0.3)
        self.mqtt.disconnect()
        self.mqtt.loop_stop()
        log(t("gw.log.stopped"))


def load_config_file(path):
    """Liest KEY=VALUE-Zeilen (Format wie systemd-EnvironmentFile) in die Umgebung.
    Bereits gesetzte Umgebungsvariablen bleiben unveraendert."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError as exc:
        sys.exit(t("gw.exit.config_unreadable", path=path, error=exc))
    for line in lines:
        line = line.strip()
        if not line or line[0] in "#;" or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


def env_str(name, default=None):
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def env_num(name, default, cast):
    value = os.environ.get(name)
    if value in (None, ""):
        return default
    try:
        return cast(value)
    except ValueError:
        sys.exit(t("gw.exit.invalid_value", name=name, value=value))


def env_bool(name, default):
    value = os.environ.get(name)
    if value in (None, ""):
        return default
    return value.strip().lower() in ("1", "true", "yes", "on", "ja")


def parse_args():
    global LANG
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config")
    pre.add_argument("--language")
    known, _ = pre.parse_known_args()
    if known.config:
        load_config_file(known.config)
    LANG = known.language or env_str("ROLLO_LANGUAGE", "de")
    if LANG not in TEXTS:
        sys.exit(t("gw.exit.unknown_language", language=LANG, available=", ".join(sorted(TEXTS))))
    default_channels = f"0={t('gw.channel.all')}, " + ", ".join(f"{n}={t('gw.channel.n', n=n)}" for n in (1, 2))

    ap = argparse.ArgumentParser(description=h("gw.help.description"))
    ap.add_argument("--config", metavar=t("gw.help.metavar_file"), help=h("gw.help.config"))
    ap.add_argument("--language", default=LANG, help=h("gw.help.language"))
    ap.add_argument("--serial-port", default=env_str("ROLLO_SERIAL_PORT", "/dev/ttyUSB0"),
                    help=h("gw.help.serial_port"))
    ap.add_argument("--baud", type=int, default=env_num("ROLLO_BAUD", 115200, int))
    ap.add_argument("--startup-delay", type=float, default=env_num("ROLLO_STARTUP_DELAY", 2.5, float),
                    help=h("gw.help.startup_delay"))
    ap.add_argument("--reply-timeout", type=float, default=env_num("ROLLO_REPLY_TIMEOUT", 4.0, float),
                    help=h("gw.help.reply_timeout"))

    ap.add_argument("--mqtt-host", default=env_str("MQTT_HOST", "localhost"))
    ap.add_argument("--mqtt-port", type=int, default=env_num("MQTT_PORT", 1883, int))
    ap.add_argument("--mqtt-user", default=env_str("MQTT_USER"))
    ap.add_argument("--mqtt-password", default=env_str("MQTT_PASSWORD"),
                    help=h("gw.help.mqtt_password"))
    ap.add_argument("--client-id", default=env_str("MQTT_CLIENT_ID", "rollo-gateway"))
    ap.add_argument("--base-topic", default=env_str("ROLLO_BASE_TOPIC", "rollo"))

    ap.add_argument("--remote-id", default=env_str("ROLLO_REMOTE_ID"),
                    help=h("gw.help.remote_id"))
    ap.add_argument("--channel", action="append", metavar="NR=NAME",
                    help=h("gw.help.channel", default=default_channels))
    ap.add_argument("--group-channels", default=os.environ.get("ROLLO_GROUP_CHANNELS", "1,2"),   # leer = aus
                    help=h("gw.help.group_channels"))
    ap.set_defaults(ha_discovery=env_bool("ROLLO_HA_DISCOVERY", True))
    ap.add_argument("--ha-discovery", dest="ha_discovery", action="store_true", help=h("gw.help.ha_on"))
    ap.add_argument("--no-ha-discovery", dest="ha_discovery", action="store_false", help=h("gw.help.ha_off"))
    ap.add_argument("--runtime-up", default=env_str("ROLLO_RUNTIME_UP", "30"),
                    help=h("gw.help.runtime_up"))
    ap.add_argument("--runtime-down", default=env_str("ROLLO_RUNTIME_DOWN", "30"),
                    help=h("gw.help.runtime_down"))
    ap.add_argument("--stop-lead", type=float, default=env_num("ROLLO_STOP_LEAD", 0.03, float),
                    help=h("gw.help.stop_lead"))
    ap.add_argument("--position-interval", type=float, default=env_num("ROLLO_POSITION_INTERVAL", 1.0, float),
                    help=h("gw.help.position_interval"))
    ap.add_argument("--position-tolerance", type=float, default=env_num("ROLLO_POSITION_TOLERANCE", 1.0, float),
                    help=h("gw.help.position_tolerance"))
    ap.add_argument("--verbose", action="store_true", default=env_bool("ROLLO_VERBOSE", False),
                    help=h("gw.help.verbose"))
    args = ap.parse_args()

    if not args.channel:
        channels = env_str("ROLLO_CHANNELS")
        if channels:
            args.channel = [c.strip() for c in channels.split(";") if c.strip()]
    return args


def main():
    gw = Gateway(parse_args())
    signal.signal(signal.SIGTERM, lambda *_: gw.stop_event.set())
    signal.signal(signal.SIGINT, lambda *_: gw.stop_event.set())
    gw.run()


if __name__ == "__main__":
    main()
