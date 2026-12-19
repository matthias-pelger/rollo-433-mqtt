# Entwicklung

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/development.md)
<!-- i18n:languages:end -->

## Aufbau des Repositorys

| Ordner | Inhalt |
|---|---|
| `firmware/` | Arduino-Sketches für den Nano (Kombi, Sender, Empfänger, Sniffer) |
| `firmware/libraries/RCSwitch/` | angepasste RC-Switch-Bibliothek (mit Patch und Lizenz) |
| `firmware/tests/host/` | Test der Bibliothek und der Sendelogik auf dem PC |
| `gateway/` | MQTT-Gateway für den Raspberry Pi (Python), Dienstdatei, Konfigurationsvorlage |
| `gateway/tests/` | Integrationstests mit echtem Broker und simuliertem Nano |
| `iobroker/` | ioBroker-Skript und Tests |
| `docs/de/`, `docs/en/` | Dokumentation je Sprache |
| `docs/images/` | Zeichnungen (je Sprache eine SVG-Datei, erzeugt) |
| `i18n/` | Übersetzungskataloge (`de.json`, `en.json`, …) |
| `tools/` | `i18n.py` (Übersetzungswerkzeug), `make_svgs.py` (Zeichnungen) |

## Tests ausführen

Alle Tests laufen ohne Hardware.

```bash
# Gateway (benötigt mosquitto, python3-paho-mqtt, python3-serial)
sh gateway/tests/run_all.sh

# ioBroker-Skript (benötigt Node.js)
node iobroker/tests/test.js

# RC-Switch-Anpassung und Sendelogik (benötigt g++ und make)
make -C firmware/tests/host

# Übersetzungen, erzeugte Dateien, Links
python3 tools/i18n.py check
```

Die Tests laufen auch automatisch in GitHub Actions (`.github/workflows/tests.yml`).

- **Gateway-Tests:** `test_events_groups.py` (Befehle, Handsender, Kanalgruppe, Last Will), `test_position.py` (Positionsmodell, Zielpositionen, Richtungsumkehr), `test_config.py` (Konfiguration), `test_language.py` (Sprachen und Fehlercodes). Mit `NANO_DELAY=0.4` antwortet der simulierte Nano wie der echte erst nach der Sendedauer.
- **ioBroker-Test:** Er arbeitet mit einer Nachbildung der Funktionen des JavaScript-Adapters (`iobroker/tests/harness.js`), nicht mit einem echten ioBroker.
- **Host-Test:** `test_rcswitch.cpp` enthält eine **Kopie** der Sendelogik aus dem Kombi-Sketch. Ändere beide gemeinsam.
- **Sketches:** Sie werden nicht automatisch kompiliert und müssen auf echter Hardware getestet werden.

## Zeichnungen und Übersetzungen

Texte stehen in `i18n/<Sprache>.json`. Die Zeichnungen (`docs/images/*.<Sprache>.svg`), die Texte der Sketches (`rollo_i18n.h`) und die Textblöcke in Gateway und ioBroker-Skript werden daraus erzeugt:

```bash
python3 tools/i18n.py build    # erzeugte Dateien aktualisieren
python3 tools/i18n.py check    # Vollständigkeit und Konsistenz prüfen
python3 tools/i18n.py status   # Übersicht je Sprache
```

Details: [TRANSLATING.md](TRANSLATING.md).

## Bekannte Grenzen und Ideen

- Die Position ist eine Schätzung aus der Laufzeit (kein Feedback vom Motor).
- Die Folgecodes `0x1E`/`0x3C` des Handsenders werden ignoriert; ihre genaue Bedeutung für den Motor ist unbekannt.
- Das Anlernen (`learn`, `0xCC`) stammt aus einer fremden Beschreibung und ist nicht getestet.
- Das Positionsmodell kennt nur die Kanäle aus `ROLLO_GROUP_CHANNELS`.
- Home-Assistant-Discovery ist nicht mit einer echten Installation getestet.
- Mögliche Erweiterungen: weitere Kanäle, Szenen, ein Referenzlauf beim Start, MQTT mit TLS.
