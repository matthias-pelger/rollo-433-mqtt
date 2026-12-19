#!/usr/bin/env python3
"""Integrationstest: Positionsmodell, Zielpositionen, automatischer Stop, Richtungsumkehr, Handsender-Fahrten.
Mit Umgebungsvariable NANO_DELAY=0.4 antwortet der simulierte Nano erst nach 0,4 s (wie die echte Sendedauer).
Benoetigt: mosquitto, paho-mqtt, pyserial."""

import json
import os
import signal
import sys
import time

from common import Broker, Checker, FakeNano, Tester, start_gateway, wait_for

REMOTE_ID = "1234567"


def main():
    broker, c = Broker(), Checker()
    t = Tester(broker.port)
    t.publish("rollo/1/position", "40", retain=True)        # gespeicherte Position (Wiederherstellung)
    time.sleep(0.4)
    nano = FakeNano(reply_delay=float(os.environ.get("NANO_DELAY", "0")))
    gw = start_gateway(nano, broker, ["--remote-id", REMOTE_ID, "--runtime-up", "4", "--runtime-down", "4", "--position-interval", "0.3"])
    time.sleep(1.8)
    last = t.last

    def pos(ch):
        v = last(f"rollo/{ch}/position")
        return None if v is None else int(v)

    def error_code():
        return json.loads(last("rollo/error") or "{}").get("code")

    def near(v, target, tol):
        return v is not None and abs(v - target) <= tol

    def settle(ch):
        wait_for(lambda: last(f"rollo/{ch}/state") in ("stopped", "open", "closed"), 12)
        time.sleep(0.3)

    log = nano.log
    c.check("Position Kanal 1 aus gespeichertem Wert wiederhergestellt (40)", pos(1) == 40 and last("rollo/1/state") == "stopped")
    c.check("Position Kanal 2 unbekannt: nichts veroeffentlicht", last("rollo/2/position") is None)

    n0 = len(log); t.publish("rollo/2/position/set", "50"); time.sleep(0.6)
    c.check("Kanal 2 unbekannt: Zielposition 50 wird abgelehnt (Code position_unknown)", error_code() == "position_unknown" and len(log) == n0)

    # Kanal 1: 40 -> 70 (30 % = 1,2 s)
    n0 = len(log); t.publish("rollo/1/position/set", "70"); wait_for(lambda: len(log) >= n0 + 2, 6); settle(1)
    sent = log[n0:]
    c.check("Ziel 70: 1 up, danach 1 stop", [l for _, l in sent] == ["1 up", "1 stop"], str([l for _, l in sent]))
    c.check("Zeit zwischen up und stop ca. 1,1 s", len(sent) == 2 and 0.8 <= sent[1][0] - sent[0][0] <= 1.4)
    c.check("Position endet bei 70 (+-2), Zustand stopped", near(pos(1), 70, 2) and last("rollo/1/state") == "stopped", f"pos={pos(1)}")
    c.check("auto-Stop als source=auto gemeldet", json.loads(last("rollo/1/last"))["source"] == "auto")

    n0 = len(log); t.publish("rollo/1/position/set", "30"); wait_for(lambda: len(log) >= n0 + 2, 6); settle(1)
    c.check("Ziel 30: 1 down, 1 stop; Position 30 (+-2)", [l for _, l in log[n0:]] == ["1 down", "1 stop"] and near(pos(1), 30, 2), f"pos={pos(1)}")

    # Kanal 2: ganz auf -> Position wird bekannt
    t.publish("rollo/2/set", "up")
    c.check("Kanal 2 up: Zustand opening", wait_for(lambda: last("rollo/2/state") == "opening", 2))
    c.check("Kanal 2: nach der Laufzeit Position 100, Zustand open", wait_for(lambda: pos(2) == 100 and last("rollo/2/state") == "open", 7), f"pos={pos(2)}")
    c.check("Fahrt aus unbekannter Position: nur der Endwert 100 wird gemeldet", [p for tp, p, _r, _ts in t.msgs if tp == "rollo/2/position"] == ["100"])

    n0 = len(log); t.publish("rollo/2/position/set", "50"); wait_for(lambda: len(log) >= n0 + 2, 6); settle(2)
    c.check("Kanal 2 Ziel 50 (+-3)", near(pos(2), 50, 3), f"pos={pos(2)}")

    # Kanal 0: Ziel 80 -> jedes Rollo einzeln
    n0 = len(log); t.publish("rollo/0/position/set", "80"); wait_for(lambda: len(log) - n0 >= 4, 8)
    time.sleep(1.0); settle(1); settle(2)
    sent = [l for _, l in log[n0:]]
    c.check("Kanal 0 Ziel 80: Einzelbefehle fuer Kanal 1 und 2", sorted(sent) == ["1 stop", "1 up", "2 stop", "2 up"], str(sent))
    c.check("Kanal 1 und 2 stehen bei 80 (+-4)", near(pos(1), 80, 4) and near(pos(2), 80, 4), f"{pos(1)}/{pos(2)}")
    c.check("Positionsmeldungen waehrend der Fahrt (Kanal 1, bekannte Startposition)", len({int(p) for tp, p, _r, _ts in t.msgs if tp == "rollo/1/position"}) >= 8)
    c.check("Kanal 0: Mittelwert 80 und Zustand stopped", near(pos(0), 80, 4) and last("rollo/0/state") == "stopped", f"pos0={pos(0)}")

    # Richtungsumkehr
    t.publish("rollo/1/position/set", "20"); time.sleep(0.6)
    n0 = len(log); t.publish("rollo/1/position/set", "90"); wait_for(lambda: "1 stop" in [l for _, l in log[n0:]], 8); settle(1)
    c.check("Umkehr: 1 up gesendet, Ziel 90 (+-4)", "1 up" in [l for _, l in log[n0:]] and near(pos(1), 90, 4), f"pos={pos(1)}")

    # manueller Stop waehrend einer Zielfahrt
    t.publish("rollo/1/position/set", "40"); time.sleep(0.8)
    n0 = len(log); t.publish("rollo/1/set", "stop"); time.sleep(0.5)
    p_stop = pos(1); time.sleep(3.0)
    c.check("manueller Stop: Position bleibt stehen, nur ein Stop gesendet", [l for _, l in log[n0:]] == ["1 stop"] and pos(1) == p_stop and 60 <= p_stop <= 80, f"pos={p_stop}")

    # Handsender-Fahrten werden mitgerechnet
    before = pos(1)
    nano.inject(f"RX 0x{REMOTE_ID} 1 0x33\r\n"); time.sleep(1.0); nano.inject(f"RX 0x{REMOTE_ID} 1 0x55\r\n"); time.sleep(0.8)
    c.check("Handsender Kanal 1 runter 1 s: Position -25 (+-8)", near(pos(1), before - 25, 8), f"{before} -> {pos(1)}")
    b1, b2 = pos(1), pos(2)
    nano.inject(f"RX 0x{REMOTE_ID} 0 0x11\r\n"); time.sleep(0.8); nano.inject(f"RX 0x{REMOTE_ID} 0 0x55\r\n"); time.sleep(0.8)
    c.check("Handsender Kanal 0 hoch 0,8 s: beide Rollos +20 (+-8)", near(pos(1), b1 + 20, 8) and near(pos(2), b2 + 20, 8), f"{b1}->{pos(1)}, {b2}->{pos(2)}")
    nano.inject(f"RX 0x{REMOTE_ID} 2 0x11\r\n"); time.sleep(0.4); nano.inject(f"RX 0x{REMOTE_ID} 2 0x1E\r\n")
    c.check("Handsender Kanal 2 hoch + Folgecode bis Anschlag: Position 100, open", wait_for(lambda: pos(2) == 100 and last("rollo/2/state") == "open", 7), f"pos2={pos(2)}")

    n0 = len(log); t.publish("rollo/2/position/set", "100"); time.sleep(0.8)
    c.check("Ziel 100 bei Position 100: up wird zum Abgleich gesendet, Position bleibt 100", "2 up" in [l for _, l in log[n0:]] and pos(2) == 100)

    for payload in ("abc", "150", "-5"):
        t.forget("rollo/error"); t.publish("rollo/1/position/set", payload); time.sleep(0.4)
        c.check(f"Zielposition {payload!r} wird abgelehnt (Code invalid_position)", error_code() == "invalid_position")
    t.forget("rollo/error"); t.publish("rollo/5/position/set", "50"); time.sleep(0.4)
    c.check("Position fuer Kanal ohne Modell nicht verfuegbar (Code position_unavailable)", error_code() == "position_unavailable")

    for ch in (0, 1, 2):
        cfg = json.loads(last(f"homeassistant/cover/rollo_gw_{ch}/config") or "{}")
        c.check(f"HA-Discovery Kanal {ch} mit Positions-Topics", cfg.get("set_position_topic") == f"rollo/{ch}/position/set" and cfg.get("position_topic") == f"rollo/{ch}/position")

    gw.send_signal(signal.SIGTERM); time.sleep(1.0)
    t.stop(); broker.stop()
    return c.finish()


if __name__ == "__main__":
    sys.exit(main())
