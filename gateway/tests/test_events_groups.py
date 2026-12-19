#!/usr/bin/env python3
"""Integrationstest: MQTT-Befehle, Handsender-Ereignisse, Kanalgruppe (Kanal 0 = Kanal 1 + 2),
Fehlerfaelle, Home-Assistant-Discovery und Last Will. Benoetigt: mosquitto, paho-mqtt, pyserial."""

import json
import signal
import sys
import time

from common import Broker, Checker, FakeNano, Tester, start_gateway

REMOTE_ID = "1234567"


def main():
    broker, tester, c = Broker(), None, Checker()
    tester = Tester(broker.port)
    tester.publish("rollo/0/set", "down", retain=True)      # gespeicherter Befehl darf NICHT ausgefuehrt werden
    time.sleep(0.5)
    nano = FakeNano(fail_channels={5})
    gw = start_gateway(nano, broker, ["--remote-id", REMOTE_ID, "--runtime-up", "6", "--runtime-down", "6"])
    time.sleep(2.0)
    last = tester.last

    c.check("Status online", last("rollo/status") == "online")
    cfg = last("homeassistant/cover/rollo_gw_0/config")
    c.check("HA-Discovery vorhanden", cfg is not None and json.loads(cfg)["command_topic"] == "rollo/0/set")
    c.check("Gespeicherter Befehl wurde NICHT ausgefuehrt", "0 down" not in nano.lines())

    tester.publish("rollo/0/set", "up"); time.sleep(0.8)
    c.check("MQTT 'up' -> Nano bekam '0 up'", "0 up" in nano.lines())
    c.check("state = opening", last("rollo/0/state") == "opening")
    j = json.loads(last("rollo/0/last") or "null")
    c.check("last: source=mqtt command=up", bool(j) and j["source"] == "mqtt" and j["command"] == "up")
    time.sleep(6.3)
    c.check("nach der Laufzeit: state = open", last("rollo/0/state") == "open")

    tester.publish("rollo/0/set", "CLOSE"); time.sleep(0.6)
    c.check("Alias 'CLOSE' -> '0 down', closing", "0 down" in nano.lines() and last("rollo/0/state") == "closing")
    tester.publish("rollo/0/set", "bogus"); time.sleep(0.5)
    err = json.loads(last("rollo/error") or "{}")
    c.check("ungueltiger Befehl -> rollo/error mit Code invalid_command", err.get("code") == "invalid_command" and "bogus" in err.get("payload", ""))
    tester.publish("rollo/5/set", "up"); time.sleep(0.6)
    err = json.loads(last("rollo/error") or "{}")
    c.check("Fehlermeldung des Nano -> rollo/error mit Code nano_error", err.get("code") == "nano_error" and err.get("error", "").startswith("ERR:"))

    nano.inject(f"=== Signal empfangen ===\r\nRX 0x{REMOTE_ID} 0 0x11\r\n"); time.sleep(0.6)
    c.check("Handsender hoch -> rollo/0/remote = up", last("rollo/0/remote") == "up")
    c.check("Handsender -> state opening, source remote", last("rollo/0/state") == "opening" and json.loads(last("rollo/0/last"))["source"] == "remote")
    nano.inject(f"RX 0x{REMOTE_ID} 0 0x55\r\n"); time.sleep(0.5)
    c.check("Handsender stop -> state stopped", last("rollo/0/state") == "stopped")
    time.sleep(2.3)
    c.check("nach stop bleibt der Zustand stopped", last("rollo/0/state") == "stopped")
    nano.inject(f"RX 0x{REMOTE_ID} 0 0x33\r\n"); time.sleep(0.5)
    c.check("Handsender runter -> closing", last("rollo/0/state") == "closing" and last("rollo/0/remote") == "down")
    nano.inject("RX 0x7654321 0 0x11\r\n"); time.sleep(0.5)
    c.check("Fremde ID -> rollo/foreign, kein Zustandswechsel", last("rollo/foreign") is not None and last("rollo/0/state") == "closing")
    tester.forget("rollo/1/remote", "rollo/1/last", "rollo/0/remote")
    nano.inject(f"RX 0x{REMOTE_ID} 0 0x1E\r\n"); nano.inject(f"RX 0x{REMOTE_ID} 0 0x3C\r\n"); time.sleep(0.5)
    c.check("Folgecodes 0x1E/0x3C werden ignoriert (kein remote-Ereignis, last und Zustand unveraendert)",
            last("rollo/0/remote") is None and last("rollo/1/remote") is None and last("rollo/1/last") is None and last("rollo/0/state") == "closing")

    # ---- Kanalgruppe: Kanal 0 = Kanal 1 + 2 ----
    tester.forget("rollo/1/state", "rollo/2/state", "rollo/1/remote", "rollo/2/remote")
    tester.publish("rollo/0/set", "up"); time.sleep(0.7)
    c.check("MQTT 0/up -> state auch fuer Kanal 1 und 2 = opening", last("rollo/1/state") == "opening" and last("rollo/2/state") == "opening")
    j1 = json.loads(last("rollo/1/last"))
    c.check("last Kanal 1: source=mqtt, via_channel=0", j1["source"] == "mqtt" and j1.get("via_channel") == 0)
    c.check("MQTT 0/up erzeugt KEIN remote-Topic auf 1/2", last("rollo/1/remote") is None and last("rollo/2/remote") is None)
    nano.inject(f"RX 0x{REMOTE_ID} 0 0x33\r\n"); time.sleep(0.6)
    c.check("Handsender Kanal 0 runter -> remote auf 0, 1 und 2", last("rollo/0/remote") == "down" and last("rollo/1/remote") == "down" and last("rollo/2/remote") == "down")
    c.check("Handsender Kanal 0 -> state closing auf 1 und 2", last("rollo/1/state") == "closing" and last("rollo/2/state") == "closing")
    nano.inject(f"RX 0x{REMOTE_ID} 1 0x55\r\n"); time.sleep(0.6)
    c.check("Handsender Kanal 1 stop -> nur Kanal 1 stopped", last("rollo/1/state") == "stopped" and last("rollo/2/state") == "closing")
    j1 = json.loads(last("rollo/1/last"))
    c.check("last Kanal 1 (direkt): kein via_channel", "via_channel" not in j1 and j1["source"] == "remote")
    tester.publish("rollo/2/set", "up"); time.sleep(0.7)
    c.check("MQTT 2/up -> nur Kanal 2 opening, Kanal 1 bleibt stopped", last("rollo/2/state") == "opening" and last("rollo/1/state") == "stopped" and "2 up" in nano.lines())
    names_ok = all(last(f"homeassistant/cover/rollo_gw_{ch}/config") for ch in (0, 1, 2))
    c.check("HA-Discovery fuer Kanal 0, 1, 2 (Standardname 'Alle Rollos')", names_ok and "Alle" in json.loads(last("homeassistant/cover/rollo_gw_0/config"))["name"])

    gw.send_signal(signal.SIGKILL); time.sleep(1.5)
    c.check("Last Will: status offline nach Absturz", last("rollo/status") == "offline")

    tester.stop(); broker.stop()
    return c.finish()


if __name__ == "__main__":
    sys.exit(main())
