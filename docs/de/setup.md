# Inbetriebnahme

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/setup.md)
<!-- i18n:languages:end -->

Schritt für Schritt vom Aufbau bis zur Steuerung per MQTT.

## 1. Hardware aufbauen

Verdrahte den Nano mit dem CC1101 nach [hardware.md](hardware.md), mit Pegelwandler oder Spannungsteilern. **Das Modul darf nicht direkt mit 5-V-Signalen betrieben werden.**

## 2. Software für den Nano vorbereiten

### Arduino IDE

1. Board **Arduino Nano**, Prozessor **ATmega328P** wählen. Schlägt der Upload fehl, nimm **ATmega328P (Old Bootloader)**.
2. Bibliothek **SmartRC-CC1101-Driver-Lib** (von LSatan) über den Bibliotheksverwalter installieren.
3. Den Ordner [`firmware/libraries/RCSwitch`](../../firmware/libraries/RCSwitch/README.md) in dein Arduino-Bibliotheksverzeichnis (`Arduino/libraries/`) kopieren. Eine bereits installierte Bibliothek `rc-switch` vorher entfernen oder umbenennen: Die Original-Version dekodiert das Protokoll nicht.
4. Seriellen Monitor auf **115200 Baud** und Zeilenende **Neue Zeile** stellen.

### PlatformIO

Beispiel für eine `platformio.ini` (nicht getestet, übernimm im Zweifel die Einstellungen deines funktionierenden Projekts; der Name der Bibliothek in `lib_deps` kann abweichen):

```ini
[env:nanoatmega328]
platform = atmelavr
board = nanoatmega328
framework = arduino
monitor_speed = 115200
lib_deps = LSatan/SmartRC-CC1101-Driver-Lib
```

Die angepasste Bibliothek kopierst du nach `lib/RCSwitch/` im Projekt, den Sketch nach `src/main.ino`. Trage `rc-switch` nicht in `lib_deps` ein. Wichtig ist das Board `nanoatmega328`; mit `nanoatmega168` schlägt der Upload mit „not in sync“ fehl.

## 3. Empfang testen

1. Sketch `firmware/rollo_nano_cc1101_sniffer` hochladen.
2. Im Seriellen Monitor `m` eingeben und die Fernbedienung nah am Modul drücken. Steigt die Feldstärke deutlich an (z. B. von −95 auf −50 dBm), kommt das Funksignal an. Mit `f` und gedrückter Taste findest du die Sendefrequenz.
3. Drückst du eine Taste etwa 1 Sekunde, gibt der Sniffer die Pulsbreiten aus. Vergleiche sie mit [protocol.md](protocol.md).

## 4. ID des Handsenders auslesen

1. Sketch `firmware/rollo_nano_cc1101_empfaenger` hochladen.
2. Alle Tasten am Handsender drücken. Der Sketch zeigt ID, Kanal und Befehl an, z. B. `ID = 0x1234567`.
3. Notiere die ID. Mit dieser ID reagieren die bereits mit dem Handsender gekoppelten Motoren auch auf den Nano, ein erneutes Anlernen ist nicht nötig.

## 5. Kombi-Sketch hochladen

1. In `firmware/rollo_nano_cc1101_kombi/rollo_nano_cc1101_kombi.ino` die ID bei `REMOTE_ID_DEFAULT` eintragen (28 Bit, z. B. `0x1234567UL`). Alternativ gibst du im Seriellen Monitor `u` ein, dann wird die zuletzt empfangene ID bis zum nächsten Reset übernommen.
2. Sketch hochladen und im Seriellen Monitor testen:

| Eingabe | Wirkung |
|---|---|
| `0 up`, `0 stop`, `0 down` | alle Rollos hoch, stop, runter |
| `1 up`, `2 down` | einzelne Rollos |
| `0 0x55` | beliebiger Rohbefehl (hex) |
| `u` | zuletzt empfangene ID als Sende-ID übernehmen |
| `m` | Feldstärke 10 s lang anzeigen |
| `s`, `h` | Status, Hilfe |

Der Sketch empfängt gleichzeitig die Handsender-Signale und zeigt sie an. Beim Senden schaltet er kurz auf TX um.

Reagiert das Rollo nicht, siehe [Fehlersuche](troubleshooting.md).

## 6. Gateway auf dem Raspberry Pi

Stecke den Nano per USB an den Raspberry Pi und richte das Gateway ein, siehe [gateway.md](gateway.md): Konfigurationsdatei anlegen, Laufzeiten messen und eintragen, Dienst starten.

Test:

```bash
mosquitto_pub -t rollo/0/set -m up
mosquitto_sub -v -t 'rollo/#'
```

Beim Druck auf den Handsender erscheinen die Ereignisse auf `rollo/…/remote`. Die Sprache der Meldungen stellst du mit `ROLLO_LANGUAGE` ein, bei den Sketches mit `#define ROLLO_LANG_EN` (siehe [TRANSLATING.md](TRANSLATING.md)).

## 7. Smart Home anbinden

### ioBroker

1. MQTT-Adapter einrichten: als **Broker** (das Gateway verbindet sich mit ioBroker) oder als **Client** am selben Broker wie das Gateway mit dem Subscribe-Pattern `rollo/#`. Im Client-Modus „Nur bei Änderung speichern“ ausschalten, sonst wird derselbe Handsender-Befehl nicht erneut gemeldet.
2. Im JavaScript-Adapter ein neues Skript anlegen, den Inhalt von [`iobroker/rollo_mqtt.js`](../../iobroker/rollo_mqtt.js) einfügen und oben `CONFIG` (und bei Bedarf `LANGUAGE`) anpassen.
3. Das Skript legt unter `0_userdata.0.Rollo` je Kanal Datenpunkte an (Tasten `up`, `stop`, `down`, `command`, Position `level`, `state`, `moving`, `remote` u. a.).

### Home Assistant

Mit aktivierter MQTT-Integration erscheinen die Rollläden automatisch per Discovery. Siehe [mqtt.md](mqtt.md).

## 8. Laufzeiten abgleichen

Messe die Laufzeiten, trage sie ein und fahre jedes Rollo einmal ganz auf oder zu. Danach funktionieren Zielpositionen. Details in [gateway.md](gateway.md#positionsberechnung-einstellen).
