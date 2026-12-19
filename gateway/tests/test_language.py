#!/usr/bin/env python3
"""Test der Sprachumschaltung (ROLLO_LANGUAGE / --language): Meldungen, Fehlertexte, Hilfetexte,
Standardnamen und Fehlercodes. Benoetigt: mosquitto, paho-mqtt, pyserial."""

import json
import os
import re
import signal
import subprocess
import sys
import time

from common import GATEWAY, Broker, Checker, FakeNano, Tester, start_gateway


def run_help(lang):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ROLLO_", "MQTT_"))}
    return subprocess.run([sys.executable, GATEWAY, "--language", lang, "--help"], capture_output=True, text=True, env=env).stdout


def run_session(lang, broker, tester, error_reply="ERR: invalid channel/command"):
    """Startet das Gateway in einer Sprache, loest Fehler und Befehle aus und gibt (Fehler-JSONs, Log, Discovery-Namen) zurueck."""
    tester.msgs.clear()
    nano = FakeNano(fail_channels={5}, error_reply=error_reply)
    gw = start_gateway(nano, broker, ["--language", lang, "--runtime-up", "4", "--runtime-down", "4"])
    time.sleep(1.8)
    tester.publish("rollo/2/position/set", "50"); time.sleep(0.5)      # Position unbekannt
    tester.publish("rollo/0/set", "bogus"); time.sleep(0.5)             # ungueltiger Befehl
    tester.publish("rollo/5/set", "up"); time.sleep(0.6)                # Fehler vom Nano
    tester.publish("rollo/1/set", "up"); time.sleep(0.6)                # normaler Befehl
    names = {ch: json.loads(tester.last(f"homeassistant/cover/rollo_gw_{ch}/config") or "{}") for ch in (0, 1, 2)}
    errors = [json.loads(p) for t, p, _r, _ts in tester.msgs if t == "rollo/error"]
    gw.send_signal(signal.SIGTERM)
    log = gw.communicate(timeout=10)[1].decode("utf-8")
    return errors, log, names


def main():
    c = Checker()
    broker = Broker()
    tester = Tester(broker.port)

    # --- Standard (de) ---
    errors, log, names = run_session("de", broker, tester)
    by_code = {e["code"]: e for e in errors}
    c.check("de: Fehlercodes position_unknown, invalid_command, nano_error", {"position_unknown", "invalid_command", "nano_error"} <= set(by_code), str(sorted(by_code)))
    c.check("de: Fehlertext deutsch", "Position unbekannt" in by_code["position_unknown"]["error"] and "ungültiger Kanal/Befehl" in by_code["invalid_command"]["error"])
    c.check("de: Log deutsch", "Gateway gestartet" in log and "Befehl Kanal 1 up (mqtt) -> OK" in log and "Rollo Kanal 1: Laufzeit auf 4.0 s" in log, log[:200].replace("\n", " | "))
    c.check("de: Standardnamen in Home Assistant", names[0]["name"] == "Alle Rollos" and names[1]["name"] == "Rollo 1" and names[1]["device"]["name"] == "Rollo-Gateway")

    # --- Englisch ---
    errors, log, names = run_session("en", broker, tester)
    by_code = {e["code"]: e for e in errors}
    c.check("en: gleiche Fehlercodes wie auf Deutsch", {"position_unknown", "invalid_command", "nano_error"} <= set(by_code), str(sorted(by_code)))
    c.check("en: Fehlertext englisch", "position unknown" in by_code["position_unknown"]["error"] and by_code["invalid_command"]["error"] == "invalid channel/command")
    c.check("en: Log englisch", "Gateway started" in log and "Command channel 1 up (mqtt) -> OK" in log and "Shutter channel 1: runtime up 4.0 s" in log and "Invalid command" in log, log[:200].replace("\n", " | "))
    c.check("en: Standardnamen in Home Assistant", names[0]["name"] == "All shutters" and names[1]["name"] == "Shutter 1" and names[2]["name"] == "Shutter 2" and names[1]["device"]["name"] == "Shutter gateway")

    # --- Altere Firmware antwortet mit "Fehler..." ---
    errors, log, names = run_session("en", broker, tester, error_reply="Fehler: ungueltiger Kanal/Befehl")
    c.check("aeltere Firmware ('Fehler: ...') wird als Fehlerantwort erkannt", any(e["code"] == "nano_error" and e["error"].startswith("Fehler") for e in errors))

    # --- Hilfetexte und Sprachwahl ---
    de_help, en_help = run_help("de"), run_help("en")
    c.check("--help deutsch", "MQTT-Gateway für den Rollo-Nano" in de_help and "serielle Schnittstelle" in de_help)
    c.check("--help englisch", "MQTT gateway for the shutter Nano" in en_help and "serial port" in en_help and "0 %" in en_help)
    out = subprocess.run([sys.executable, GATEWAY, "--language", "xx"], capture_output=True, text=True)
    c.check("unbekannte Sprache -> Fehlermeldung mit verfuegbaren Sprachen", out.returncode != 0 and "xx" in out.stderr and "de" in out.stderr and "en" in out.stderr, out.stderr.strip()[:100])
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ROLLO_", "MQTT_"))}
    env.update(ROLLO_LANGUAGE="en", MQTT_PORT="abc")
    out = subprocess.run([sys.executable, GATEWAY], capture_output=True, text=True, env=env)
    c.check("ROLLO_LANGUAGE=en: Konfigurationsfehler englisch", "Invalid value for MQTT_PORT" in out.stderr, out.stderr.strip()[:100])

    tester.stop(); broker.stop()
    return c.finish()


if __name__ == "__main__":
    sys.exit(main())
