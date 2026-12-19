# MQTT-Schnittstelle

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/mqtt.md)
<!-- i18n:languages:end -->

Das Gateway (`gateway/rollo_mqtt_gateway.py`) nimmt Befehle per MQTT entgegen und veröffentlicht Zustände und Handsender-Ereignisse. Das Basis-Topic ist standardmäßig `rollo` (`ROLLO_BASE_TOPIC`). `<k>` steht für den Kanal: `0` = alle Rollos, `1` und `2` = einzelne Rollos.

## Topics

| Topic | Richtung | Gespeichert (retained) | Inhalt |
|---|---|---|---|
| `rollo/<k>/set` | ein | nein (wird ignoriert) | Befehl: `up`, `stop`, `down` (auch `open`, `close`, `hoch`, `runter`), Groß-/Kleinschreibung egal |
| `rollo/<k>/position/set` | ein | nein (wird ignoriert) | Zielposition 0 bis 100 (Prozent offen) |
| `rollo/<k>/position` | aus | ja | aktuelle berechnete Position 0 bis 100 (ganze Zahl) |
| `rollo/<k>/state` | aus | ja | `opening`, `closing`, `stopped`, `open`, `closed` |
| `rollo/<k>/remote` | aus | nein | Befehl, der mit dem **Handsender** ausgelöst wurde (`up`, `stop`, `down`, sonst `0xNN`; die Folgecodes `0x1E`/`0x3C` werden nicht gemeldet) |
| `rollo/<k>/last` | aus | ja | JSON des zuletzt ausgeführten Befehls (siehe unten) |
| `rollo/foreign` | aus | nein | JSON eines Signals mit fremder ID (nur wenn `ROLLO_REMOTE_ID` gesetzt ist) |
| `rollo/error` | aus | nein | JSON mit Fehlermeldung |
| `rollo/status` | aus | ja | `online` oder `offline` (Last Will; `offline` auch bei getrenntem Nano) |

### Beispiel-Nachrichten

`rollo/1/last`:

```json
{"command": "up", "source": "remote", "time": "2026-12-10T12:00:00+0100"}
```

`source` ist `mqtt` (vom Gateway gesendet), `remote` (Handsender) oder `auto` (automatischer Stop bei einer Zielposition). Bei Einzelkanälen steht zusätzlich `"via_channel": 0`, wenn der Befehl über Kanal 0 kam.

`rollo/error`:

```json
{"channel": 1, "code": "position_unknown", "error": "Position unbekannt - einmal ganz öffnen oder schließen"}
```

`code` ist sprachunabhängig und für Automationen gedacht, `error` ist der Text in der eingestellten Sprache (`ROLLO_LANGUAGE`). Codes: `invalid_command`, `invalid_position`, `position_unavailable`, `position_unknown`, `nano_not_connected`, `write_error`, `no_reply`, `nano_error`.

`rollo/foreign`:

```json
{"id": "7654321", "channel": 0, "command": "up", "code": "0x11", "time": "2026-12-10T12:00:00+0100"}
```

## Kanal 0 (alle Rollos)

- Ein Befehl auf Kanal 0 (per MQTT oder Handsender) wird **immer auch auf den Einzelkanälen gemeldet** (`ROLLO_GROUP_CHANNELS`, Standard `1,2`): Zustand, Position und `last` gelten für 0, 1 und 2.
- Bei Handsender-Befehlen auf Kanal 0 erscheint der Befehl zusätzlich auf `rollo/1/remote` und `rollo/2/remote`. So lösen Automationen auf einem Einzelkanal auch aus, wenn „alle“ gedrückt wird.
- `rollo/0/position` ist der Mittelwert der Einzelkanäle, `rollo/0/state` der gemeinsame Zustand (`opening`, wenn mindestens ein Rollo öffnet, usw.).
- Zielpositionen auf Kanal 0 fährt das Gateway für jedes Rollo einzeln an (über Kanal 1 und 2, je mit eigenem Stop).

## Position

- Die Position wird aus der Laufzeit berechnet (siehe [Gateway](gateway.md)). Sie ist eine Schätzung, kein Messwert.
- Nach dem ersten Start ist sie **unbekannt**, bis das Rollo einmal ganz auf oder zu gefahren ist. Zwischenwerte als Ziel werden bis dahin mit einer Meldung auf `rollo/error` abgelehnt, ganz auf (100) und ganz zu (0) funktionieren immer.
- Ein Ziel von 0 oder 100 sendet immer `down` bzw. `up` und gleicht so die berechnete Position am Anschlag ab.
- Ein neues Ziel während der Fahrt kehrt bei Bedarf um. Ein manuelles `up`, `down` oder `stop` bricht eine Zielfahrt ab.
- Fahrten mit dem Handsender werden mitgerechnet.
- Nach einem Neustart liest das Gateway die zuletzt gespeicherte Position von `rollo/<k>/position` wieder ein.

## Beispiele (Mosquitto-Kommandozeile)

```bash
# Rollo 1 öffnen, Rollo 2 anhalten, beide schließen
mosquitto_pub -t rollo/1/set -m up
mosquitto_pub -t rollo/2/set -m stop
mosquitto_pub -t rollo/0/set -m down

# Rollo 1 auf 40 % fahren (das Gateway entscheidet über up/down und sendet stop)
mosquitto_pub -t rollo/1/position/set -m 40

# alles mitlesen, auch die Handsender-Ereignisse
mosquitto_sub -v -t 'rollo/#'
```

## Home Assistant

Mit `ROLLO_HA_DISCOVERY=true` (Standard) meldet das Gateway die Kanäle per MQTT-Discovery als Rollladen (`cover`, Geräteklasse `shutter`) an, mit Tasten für Öffnen, Schließen, Stopp und einem Positionsregler. Die Namen kommen aus `ROLLO_CHANNELS` (ohne Angabe die Standardnamen der Sprache `ROLLO_LANGUAGE`). Ändert sich der Name, bleibt die alte Entität in Home Assistant bestehen, bis du sie löschst.

> Die Discovery-Meldungen wurden gegen Mosquitto getestet, aber nicht mit einer echten Home-Assistant-Installation.

## ioBroker

Das Skript [`iobroker/rollo_mqtt.js`](../../iobroker/rollo_mqtt.js) legt Datenpunkte unter `0_userdata.0.Rollo` an, sendet deren Änderungen per MQTT und spiegelt Position, Zustand und Handsender-Befehle zurück. Einrichtung und Datenpunkte stehen im Kopf der Datei und in der [Inbetriebnahme](setup.md).
