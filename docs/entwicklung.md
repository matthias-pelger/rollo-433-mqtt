# Entwicklung

## Aufbau des Repositorys

| Ordner | Inhalt |
|---|---|
| `firmware/` | Arduino-Sketches für den Nano (Kombi, Sender, Empfänger, Sniffer) |
| `firmware/libraries/RCSwitch/` | angepasste RC-Switch-Bibliothek (mit Patch und Lizenz) |
| `firmware/tests/host/` | Test der Bibliothek und der Sendelogik auf dem PC |
| `gateway/` | MQTT-Gateway für den Raspberry Pi (Python), Dienstdatei, Konfigurationsvorlage |
| `gateway/tests/` | Integrationstests mit echtem Broker und simuliertem Nano |
| `iobroker/` | ioBroker-Skript und Tests |
| `docs/` | Dokumentation und Zeichnungen |

## Tests ausführen

Alle Tests laufen ohne Hardware.

```bash
# Gateway (benötigt mosquitto, python3-paho-mqtt, python3-serial)
sh gateway/tests/run_all.sh

# ioBroker-Skript (benötigt Node.js)
node iobroker/tests/test.js

# RC-Switch-Anpassung und Sendelogik (benötigt g++ und make)
make -C firmware/tests/host
```

Die Tests laufen auch automatisch in GitHub Actions (`.github/workflows/tests.yml`).

- **Gateway-Tests:** `test_events_groups.py` (Befehle, Handsender, Kanalgruppe, Last Will), `test_position.py` (Positionsmodell, Zielpositionen, Richtungsumkehr), `test_config.py` (Konfiguration). Mit `NANO_DELAY=0.4` antwortet der simulierte Nano wie der echte erst nach der Sendedauer.
- **ioBroker-Test:** Er arbeitet mit einer Nachbildung der Funktionen des JavaScript-Adapters (`iobroker/tests/harness.js`), nicht mit einem echten ioBroker.
- **Host-Test:** `test_rcswitch.cpp` enthält eine **Kopie** der Sendelogik aus dem Kombi-Sketch. Ändere beide gemeinsam.
- **Sketches:** Sie werden nicht automatisch kompiliert und müssen auf echter Hardware getestet werden.

## Zeichnungen neu erzeugen

```bash
python3 docs/images/make_svgs.py
```

Das Script schreibt die vier SVG-Dateien in `docs/images/`.

## Bekannte Grenzen und Ideen

- Die Position ist eine Schätzung aus der Laufzeit (kein Feedback vom Motor).
- Die Befehle `uphold`/`downhold` (`0x1E`/`0x3C`) sind nicht am Motor getestet, und die Bedeutung ist nur vermutet.
- Das Anlernen (`learn`, `0xCC`) stammt aus einer fremden Beschreibung und ist nicht getestet.
- Das Positionsmodell kennt nur die Kanäle aus `ROLLO_GROUP_CHANNELS`.
- Home-Assistant-Discovery ist nicht mit einer echten Installation getestet.
- Mögliche Erweiterungen: weitere Kanäle, Szenen, ein Referenzlauf beim Start, MQTT mit TLS.
