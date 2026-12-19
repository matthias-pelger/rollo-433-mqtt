"""Gemeinsame Hilfen fuer die Integrationstests des MQTT-Gateways.

Die Tests starten einen echten Mosquitto-Broker (Binary "mosquitto" muss installiert sein), einen
simulierten Nano (Pseudo-Terminal) und das Gateway als Unterprozess. Es wird keine Hardware benoetigt.
"""

import os
import pty
import socket
import subprocess
import sys
import threading
import time

import paho.mqtt.client as mqtt

HERE = os.path.dirname(os.path.abspath(__file__))
GATEWAY = os.path.join(HERE, "..", "rollo_mqtt_gateway.py")
CONF_TEMPLATE = os.path.join(HERE, "..", "rollo-gateway.conf.example")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Broker:
    """Mosquitto auf einem freien Port, ohne Anmeldung, ohne Speicherung auf der Platte.

    Bewusst ohne Konfigurationsdatei: Mosquitto 2.x lauscht dann nur lokal und erlaubt anonyme Clients,
    und der Start haengt nicht davon ab, ob der Broker eine Datei in /tmp lesen darf."""

    def __init__(self):
        self.port = free_port()
        self.proc = subprocess.Popen(["mosquitto", "-p", str(self.port)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return
            except OSError:
                time.sleep(0.1)
        self.proc.terminate()
        output = self.proc.communicate(timeout=5)[1].decode("utf-8", "replace").strip()
        raise RuntimeError(f"Mosquitto startet nicht (Exit-Code {self.proc.returncode}): {output}")

    def stop(self):
        self.proc.terminate()
        self.proc.communicate(timeout=5)


class FakeNano:
    """Simulierter Nano am Pseudo-Terminal: protokolliert Zeilen, antwortet mit OK (oder Fehler)."""

    def __init__(self, reply_delay=0.0, fail_channels=(), error_reply="ERR: invalid channel/command"):
        self.master, slave = pty.openpty()
        self.port = os.ttyname(slave)
        self._slave = slave
        self.log = []                      # (Zeitpunkt, Zeile)
        self.reply_delay = reply_delay
        self.fail_channels = set(fail_channels)
        self.error_reply = error_reply
        threading.Thread(target=self._run, daemon=True).start()

    def lines(self):
        return [line for _, line in self.log]

    def inject(self, data):
        """Zeile(n) so senden, als kaemen sie vom Nano (z.B. 'RX 0x1234567 0 0x11')."""
        os.write(self.master, data if isinstance(data, bytes) else data.encode())

    def _run(self):
        buf = b""
        while True:
            try:
                data = os.read(self.master, 64)
            except OSError:
                return
            buf += data
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode().strip()
                self.log.append((time.monotonic(), line))
                time.sleep(self.reply_delay)
                channel = int(line.split()[0])
                if channel in self.fail_channels:
                    os.write(self.master, self.error_reply.encode() + b"\r\n")
                else:
                    os.write(self.master, b"OK\r\n")


class Tester:
    """MQTT-Client, der alles unter # mitschreibt."""

    def __init__(self, port):
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="tester")
        except AttributeError:
            self.client = mqtt.Client(client_id="tester")
        self.msgs = []                      # (Topic, Payload, retain, Zeitpunkt)
        self.client.on_message = lambda c, u, m: self.msgs.append((m.topic, m.payload.decode(), m.retain, time.monotonic()))
        self.client.connect("127.0.0.1", port)
        self.client.loop_start()
        self.client.subscribe("#")

    def publish(self, topic, payload, retain=False):
        self.client.publish(topic, payload, retain=retain)

    def last(self, topic):
        for t, p, _r, _ts in reversed(self.msgs):
            if t == topic:
                return p
        return None

    def forget(self, *topics):
        self.msgs[:] = [m for m in self.msgs if m[0] not in topics]

    def stop(self):
        self.client.loop_stop()


class Checker:
    def __init__(self):
        self.failures = 0
        self.total = 0

    def check(self, name, cond, extra=""):
        self.total += 1
        print(("OK    " if cond else "FEHLER"), name, extra)
        if not cond:
            self.failures += 1
        return cond

    def finish(self):
        print(f"{self.total - self.failures} von {self.total} Pruefungen bestanden")
        return 1 if self.failures else 0


def start_gateway(nano, broker, extra_args=(), env_extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ROLLO_", "MQTT_"))}
    env.update(env_extra or {})
    args = [sys.executable, GATEWAY, "--serial-port", nano.port, "--startup-delay", "0.3",
            "--mqtt-host", "127.0.0.1", "--mqtt-port", str(broker.port), *extra_args]
    return subprocess.Popen(args, stderr=subprocess.PIPE, env=env)


def wait_for(cond, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return cond()
