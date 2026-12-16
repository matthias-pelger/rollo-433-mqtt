# Rollo 433 MQTT

**Funk-Rohrmotoren (433,92 MHz) per MQTT steuern: mit Positionsberechnung, Zielposition in Prozent und Erfassung des Handsenders.**

[![Tests](https://github.com/matthias-pelger/rollo-433-mqtt/actions/workflows/tests.yml/badge.svg)](https://github.com/matthias-pelger/rollo-433-mqtt/actions/workflows/tests.yml)

Ein Arduino Nano mit CC1101-Funkmodul spricht das Funkprotokoll eines vorhandenen Handsenders. Ein Gateway auf dem Raspberry Pi verbindet ihn per USB mit dem MQTT-Broker. So lassen sich die Rollläden aus ioBroker, Home Assistant oder jeder anderen MQTT-Software steuern, und Tastendrücke am Handsender werden ebenfalls erfasst.

![Systemübersicht](docs/images/architektur.svg)

## Funktionen

- **Steuerung per MQTT:** hoch, stop, runter für einzelne Rollos oder alle gemeinsam (Kanal 0).
- **Zielposition:** Rollo auf einen Prozentwert fahren (0 % = geschlossen, 100 % = offen). Das Gateway entscheidet selbst über hoch oder runter und sendet zur richtigen Zeit stop.
- **Positionsberechnung** aus der Laufzeit. Die Position wird per MQTT gemeldet, gespeichert und nach einem Neustart wiederhergestellt.
- **Handsender wird mitgehört:** Tastendrücke erscheinen per MQTT, die Fahrten werden in die Position eingerechnet.
- **Kanalgruppe:** Ein Befehl auf Kanal 0 wird immer auch für die Einzelkanäle gemeldet.
- **ioBroker-Skript** und **Home-Assistant-Discovery**.
- **Dokumentiertes Funkprotokoll**, [Zeichnungen der Schaltung](docs/hardware.md) und Tests, die ohne Hardware laufen.

## Hardware

- Arduino Nano V3 (ATmega328P)
- CC1101-Funkmodul, 433-MHz-Ausführung (3,3 V)
- Pegelwandler (TXS0108E o. ä.) **oder** 4 × 1 kΩ + 4 × 2 kΩ als Spannungsteiler
- Raspberry Pi und MQTT-Broker (z. B. Mosquitto oder der MQTT-Adapter von ioBroker)

Verdrahtung, Pinbelegung und Stromversorgung: [docs/hardware.md](docs/hardware.md).

![Verdrahtung mit Pegelwandler](docs/images/verdrahtung-pegelwandler.svg)

> **Achtung:** Das CC1101 arbeitet mit 3,3 V. Die Signale vom Nano müssen auf 3,3 V heruntergesetzt werden, sonst kann das Modul Schaden nehmen.

## Schnellstart

1. Hardware aufbauen ([Verdrahtung](docs/hardware.md)).
2. Bibliothek **SmartRC-CC1101-Driver-Lib** installieren und die **angepasste RC-Switch-Bibliothek** aus [`firmware/libraries/RCSwitch`](firmware/libraries/RCSwitch/README.md) einbinden.
3. Mit dem Sketch `rollo_nano_cc1101_sniffer` den Empfang prüfen, mit `rollo_nano_cc1101_empfaenger` die **ID deines Handsenders** auslesen.
4. ID im Sketch `rollo_nano_cc1101_kombi` eintragen und auf den Nano laden.
5. Gateway auf dem Raspberry Pi einrichten ([Gateway](docs/gateway.md)).
6. Testen:

   ```bash
   mosquitto_pub -t rollo/0/set -m up
   mosquitto_pub -t rollo/1/position/set -m 40
   mosquitto_sub -v -t 'rollo/#'
   ```

Die ausführliche Anleitung steht in [docs/inbetriebnahme.md](docs/inbetriebnahme.md).

## Firmware

| Sketch | Zweck |
|---|---|
| [`rollo_nano_cc1101_kombi`](firmware/rollo_nano_cc1101_kombi) | **Hauptsketch:** sendet Befehle und meldet den Handsender (für das Gateway) |
| [`rollo_nano_cc1101_sender`](firmware/rollo_nano_cc1101_sender) | nur Senden, Steuerung über den Seriellen Monitor |
| [`rollo_nano_cc1101_empfaenger`](firmware/rollo_nano_cc1101_empfaenger) | nur Empfangen: zeigt ID, Kanal und Befehl des Handsenders |
| [`rollo_nano_cc1101_sniffer`](firmware/rollo_nano_cc1101_sniffer) | Diagnose: Feldstärke, Frequenzscan, Pulsbreiten beliebiger Signale |

## MQTT in Kürze

| Topic | Richtung | Inhalt |
|---|---|---|
| `rollo/<k>/set` | ein | `up`, `stop`, `down` |
| `rollo/<k>/position/set` | ein | Zielposition 0 bis 100 |
| `rollo/<k>/position` | aus | berechnete Position in Prozent |
| `rollo/<k>/state` | aus | `opening`, `closing`, `stopped`, `open`, `closed` |
| `rollo/<k>/remote` | aus | Befehl vom Handsender |
| `rollo/status` | aus | `online` / `offline` |

`<k>` ist der Kanal: 0 = alle Rollos, 1 und 2 = einzelne Rollos. Alle Topics und Beispiele: [docs/mqtt.md](docs/mqtt.md).

## Repository

```
firmware/     Arduino-Sketches (Nano + CC1101), angepasste RC-Switch-Bibliothek, Host-Tests
gateway/      MQTT-Gateway für den Raspberry Pi (Python), systemd-Dienst, Konfigurationsvorlage, Tests
iobroker/     ioBroker-Skript und Tests
docs/         Dokumentation und Zeichnungen
```

Dokumentation: [Hardware](docs/hardware.md) · [Funkprotokoll](docs/protokoll.md) · [MQTT](docs/mqtt.md) · [Gateway](docs/gateway.md) · [Inbetriebnahme](docs/inbetriebnahme.md) · [Fehlersuche](docs/fehlersuche.md) · [Entwicklung](docs/entwicklung.md)

## Getestet mit

- Arduino Nano (Klon AZDeliver AZ-Nano V3, CH340) mit CC1101-Modul (433 MHz)
- Funk-Rohrmotoren von Rohrmotor24 mit dem zugehörigen Handsender, zwei Rollos (Kanal 1 und 2, Kanal 0 = beide)
- Raspberry Pi mit systemd und ioBroker (MQTT-Adapter)

Nicht mit echter Hardware getestet: die Home-Assistant-Discovery (nur gegen Mosquitto), die Befehle `uphold` und `downhold` sowie das Anlernen (`learn`). Andere Handsender oder Motoren können ein abweichendes Protokoll verwenden.

## Hinweise

- **Sicherheit:** Das Funkprotokoll hat keine Verschlüsselung und keinen Wechselcode, aufgezeichnete Signale lassen sich wiederholen. Der Broker sollte mit Benutzer und Passwort abgesichert sein.
- **Einklemmschutz:** Automatische Fahrten (Zielposition, Zeitpläne) können Personen, Tiere oder Gegenstände einklemmen. Das Projekt ersetzt keine Sicherheitseinrichtung. Die Endschalter der Motoren bleiben aktiv.
- **Funk:** Das 433-MHz-Band ist für Funkanwendungen mit begrenzter Leistung und Sendedauer freigegeben. Prüfe die Vorschriften deines Landes; die Sendeleistung lässt sich mit `TX_POWER_DBM` senken.
- **Position:** Sie ist eine Schätzung aus der Laufzeit. Ein ganzer Lauf bis zum Anschlag gleicht sie ab.
- **Haftung:** Nutzung auf eigene Verantwortung, ohne Gewähr (siehe Lizenz).

## Tests

```bash
sh gateway/tests/run_all.sh          # Gateway, mit Mosquitto und simuliertem Nano
node iobroker/tests/test.js          # ioBroker-Skript
make -C firmware/tests/host          # RC-Switch-Anpassung und Sendelogik
```

Details: [docs/entwicklung.md](docs/entwicklung.md).

## Lizenz

[MIT](LICENSE). Ausnahme: Der Ordner `firmware/libraries/RCSwitch` enthält eine angepasste Kopie von [rc-switch](https://github.com/sui77/rc-switch) unter der LGPL 2.1 oder neuer.

## Danksagung

- [rc-switch](https://github.com/sui77/rc-switch) von sui77 und Mitwirkenden
- [SmartRC-CC1101-Driver-Lib](https://github.com/LSatan/SmartRC-CC1101-Driver-Lib) von LSatan (wird als Abhängigkeit installiert)
- Den Anstoß gab die Beschreibung eines Raspberry-Pi-Programms für diese Motoren in einem Forenbeitrag. Das Protokoll wurde danach am eigenen Handsender aufgezeichnet und weicht in den Zeiten von jener Beschreibung ab.

---

## English summary

Control 433.92 MHz tubular shutter motors via MQTT. An Arduino Nano with a CC1101 radio module talks the remote control's protocol (28-bit ID, 4-bit channel, 8-bit command, OOK). A Raspberry Pi gateway (Python) bridges the Nano (USB serial) to an MQTT broker. Features: up/stop/down, target position in percent (calculated from the runtime, the gateway decides on up/down and sends stop), capturing the handheld remote and publishing its commands, channel group (0 = all), ioBroker script and Home Assistant discovery. The documentation is in German. Wiring diagrams, protocol description and hardware-free tests are included. **Note:** the CC1101 is a 3.3 V device, use a level shifter or voltage dividers for the Nano's 5 V signals.
