#!/usr/bin/env python3
"""Test der Konfiguration: --config-Datei, Umgebungsvariablen (wie systemd EnvironmentFile), Vorrang,
Fehlerfaelle und ein Funktionstest nur mit Konfiguration. Benoetigt: mosquitto, paho-mqtt, pyserial."""

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

from common import CONF_TEMPLATE, GATEWAY, Broker, Checker, FakeNano, Tester, start_gateway

PARSE_CODE = """
import sys, json, importlib.util
spec = importlib.util.spec_from_file_location("gw", %r); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sys.argv = ["x"] + sys.argv[1:]
print(json.dumps(vars(m.parse_args())))
""" % GATEWAY


def clean_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ROLLO_", "MQTT_"))}
    env.update(extra or {})
    return env


def parse(*args, env=None):
    out = subprocess.run([sys.executable, "-c", PARSE_CODE, *args], capture_output=True, text=True, env=clean_env(env))
    return json.loads(out.stdout) if out.returncode == 0 else {"_err": out.stderr + out.stdout}


def main():
    c = Checker()

    a = parse("--config", CONF_TEMPLATE)
    c.check("Vorlage: Host, Remote-ID und Laufzeiten gelesen", a.get("mqtt_host") == "192.168.1.10" and a.get("remote_id") == "1234567" and a.get("runtime_up") == "1=30,2=30" and a.get("runtime_down") == "1=28,2=28", str(a.get("_err", "")))
    c.check("Vorlage: Sprache de, Kanalnamen aus der Sprache (Standard)", a.get("language") == "de" and not a.get("channel"), str(a.get("language")) + " " + str(a.get("channel")))
    with tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False) as q:
        q.write('ROLLO_CHANNELS="0=Alle Rollos;1=Rollo 1;2=Rollo 2"\n')
    a_q = parse("--config", q.name)
    os.unlink(q.name)
    c.check("Kanalliste mit Leerzeichen in Anfuehrungszeichen", a_q.get("channel") == ["0=Alle Rollos", "1=Rollo 1", "2=Rollo 2"], str(a_q.get("channel")))
    en_tpl = parse("--config", CONF_TEMPLATE + ".en")
    c.check("englische Vorlage: Sprache en", en_tpl.get("language") == "en" and en_tpl.get("mqtt_host") == "192.168.1.10", str(en_tpl.get("language")) + str(en_tpl.get("_err", "")))
    c.check("Vorlage: auskommentierte Werte -> Standardwerte", a.get("mqtt_port") == 1883 and a.get("stop_lead") == 0.03 and a.get("group_channels") == "1,2" and a.get("ha_discovery") is True and a.get("baud") == 115200)
    b = parse("--config", CONF_TEMPLATE, "--mqtt-host", "anderer-host", "--no-ha-discovery", "--runtime-up", "40")
    c.check("Kommandozeile hat Vorrang vor der Konfigdatei", b.get("mqtt_host") == "anderer-host" and b.get("ha_discovery") is False and b.get("runtime_up") == "40")
    d = parse("--config", CONF_TEMPLATE, env={"MQTT_HOST": "aus-umgebung"})
    c.check("Umgebungsvariable (systemd) hat Vorrang vor der Datei", d.get("mqtt_host") == "aus-umgebung")
    e = parse(env={"ROLLO_HA_DISCOVERY": "false", "MQTT_PORT": "1884", "ROLLO_STOP_LEAD": "0.2", "ROLLO_VERBOSE": "true", "ROLLO_GROUP_CHANNELS": ""})
    c.check("nur Umgebungsvariablen: bool/int/float/leer", e.get("ha_discovery") is False and e.get("mqtt_port") == 1884 and e.get("stop_lead") == 0.2 and e.get("verbose") is True and e.get("group_channels") == "", str(e.get("_err", "")))
    c.check("ungueltiger Zahlenwert -> verstaendliche Fehlermeldung", "MQTT_PORT" in parse(env={"MQTT_PORT": "abc"}).get("_err", ""))
    c.check("fehlende Konfigdatei -> Fehlermeldung", "nicht lesbar" in parse("--config", "/nicht/vorhanden.conf").get("_err", ""))

    # ---- Funktionstest nur mit Konfiguration -------------------------------------------------------------
    broker = Broker()
    t = Tester(broker.port)
    conf = open(CONF_TEMPLATE, encoding="utf-8").read()
    conf = re.sub(r"^MQTT_HOST=.*$", "MQTT_HOST=127.0.0.1", conf, flags=re.M)
    conf = conf.replace("#MQTT_PORT=1883", f"MQTT_PORT={broker.port}").replace("#ROLLO_STARTUP_DELAY=2.5", "ROLLO_STARTUP_DELAY=0.3")
    conf = conf.replace("ROLLO_RUNTIME_UP=1=30,2=30", "ROLLO_RUNTIME_UP=2").replace("ROLLO_RUNTIME_DOWN=1=28,2=28", "ROLLO_RUNTIME_DOWN=2")
    handle = tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False)
    handle.write(conf); handle.close()
    env_only = {k: v.strip('"') for k, v in (l.split("=", 1) for l in conf.splitlines() if re.match(r"^[A-Z_]+=", l))}

    for label, args, env in (("--config-Datei", ["--config", handle.name], {}), ("nur Umgebungsvariablen (EnvironmentFile)", [], env_only)):
        t.msgs.clear()
        nano = FakeNano()
        env = dict(env, ROLLO_SERIAL_PORT=nano.port)
        proc = subprocess.Popen([sys.executable, GATEWAY, *args], env=clean_env(env), stderr=subprocess.PIPE)
        time.sleep(1.8)
        c.check(f"[{label}] Verbindung + Status online", t.last("rollo/status") == "online")
        names = {ch: json.loads(t.last(f"homeassistant/cover/rollo_gw_{ch}/config") or "{}").get("name") for ch in (0, 1, 2)}
        c.check(f"[{label}] Kanalnamen aus ROLLO_CHANNELS", names == {0: "Alle Rollos", 1: "Rollo 1", 2: "Rollo 2"}, str(names))
        t.publish("rollo/1/set", "up"); time.sleep(0.8)
        c.check(f"[{label}] Befehl per MQTT erreicht den Nano ueber den konfigurierten Port", "1 up" in nano.lines())
        time.sleep(2.5)
        c.check(f"[{label}] Laufzeit 2 s aus der Konfig: nach 2,5 s Position 100", t.last("rollo/1/position") == "100" and t.last("rollo/1/state") == "open")
        proc.send_signal(signal.SIGTERM); time.sleep(0.8)

    os.unlink(handle.name)
    t.stop(); broker.stop()
    return c.finish()


if __name__ == "__main__":
    sys.exit(main())
