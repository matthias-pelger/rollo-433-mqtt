# Übersetzen

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/TRANSLATING.md)
<!-- i18n:languages:end -->

Alle Texte des Projekts (Meldungen der Sketches, Meldungen und Logs des Gateways, Datenpunktnamen im ioBroker, Zeichnungen, Dokumentation) werden **an einer Stelle je Sprache** gepflegt. Deutsch (`de`) und Englisch (`en`) sind enthalten. Diese Seite beschreibt, wie du Texte korrigierst oder eine Sprache ergänzt.

## Wo stehen die Texte?

| Was | Quelle | Sprachauswahl |
|---|---|---|
| Meldungen der Sketches (Serieller Monitor) | `i18n/<Code>.json`, Schlüssel `fw.*` | `#define ROLLO_LANG_EN` im Sketch (Standard: Deutsch) |
| Meldungen, Logs und Standardnamen des Gateways | `i18n/<Code>.json`, Schlüssel `gw.*` | `ROLLO_LANGUAGE=en` in der Konfigurationsdatei oder `--language en` |
| ioBroker-Skript (Namen, Logs) | `i18n/<Code>.json`, Schlüssel `iob.*` | `const LANGUAGE = 'en';` am Anfang des Skripts |
| Zeichnungen | `i18n/<Code>.json`, Schlüssel `svg.*` | Datei `docs/images/<Name>.<Code>.svg` |
| Dokumentation | `docs/<Code>/*.md`, `README.<Code>.md` | Sprachumschalter am Anfang jeder Seite |

Deutsch ist in Firmware, Gateway und ioBroker-Skript die Standardsprache, bestehende Installationen behalten also ihre Sprache. Englisch ist die Referenz des Katalogs: Fehlende Texte einer Sprache fallen auf Englisch zurück.

## Einen Text ändern

1. Den Text in `i18n/<Code>.json` ändern (flache Schlüssel, ein Text je Zeile). Platzhalter wie `{port}` müssen in jeder Sprache erhalten bleiben.
2. Die abgeleiteten Dateien neu erzeugen und prüfen:

   ```bash
   python3 tools/i18n.py build
   python3 tools/i18n.py check
   ```

3. Den Katalog **und** die erzeugten Dateien einchecken (`rollo_i18n.h`, die Textblöcke zwischen den Markierungen in `rollo_mqtt_gateway.py` und `rollo_mqtt.js`, die SVG-Dateien). `check` meldet erzeugte Dateien, die nicht mehr aktuell sind.

Texte der Sketches müssen reines ASCII sein (keine Umlaute), weil Serieller Monitor und AVR-Zeichensätze verschieden sind. Antworten des Nano an das Gateway beginnen mit `ERR:` (Schlüssel `fw.err.*`); das Gateway akzeptiert auch das alte deutsche Präfix `Fehler`.

## Einen neuen Schlüssel ergänzen

1. Den Schlüssel im Code verwenden: `t('gw.…')` im Gateway, `t('iob.…')` im ioBroker-Skript, `T('svg.…')` in `tools/make_svgs.py`, Makros `T_FW_…` in den Sketches (das Makro leitet sich vom Schlüssel ab, z. B. wird `fw.err.invalid` zu `T_FW_ERR_INVALID`).
2. Den Schlüssel in **jeden** Katalog eintragen (`de.json`, `en.json`, weitere Sprachen).
3. `build` und `check` ausführen. `check` findet fehlende Schlüssel, im Code verwendete, aber nicht im Katalog stehende Schlüssel, nie verwendete Schlüssel, abweichende Platzhalter und fest eingebaute Texte in den Sketches.

## Eine Sprache hinzufügen

```bash
python3 tools/i18n.py new-language fr Français
```

Das legt `i18n/fr.json` an (eine Kopie der englischen Texte als Startpunkt) und kopiert die Dokumente nach `docs/fr/`, `README.fr.md`, `firmware/libraries/RCSwitch/README.fr.md` und `gateway/rollo-gateway.conf.example.fr`. Danach:

1. `i18n/fr.json` übersetzen (auch `meta.language_name`).
2. Die kopierten Dokumente übersetzen. `check` vergleicht Überschriften, Codeblöcke, Tabellenzeilen, Bilder und Links mit der Referenz und meldet Unterschiede, eine veraltete Übersetzung fällt also auf.
3. `build` und `check` ausführen. Der Sprachumschalter am Anfang jedes Dokuments und die Zeichnungen `docs/images/*.fr.svg` werden erzeugt.
4. Die Sprache verwenden: `#define ROLLO_LANG_FR` in den Sketches, `ROLLO_LANGUAGE=fr` für das Gateway, `LANGUAGE = 'fr'` für ioBroker.

## Stand prüfen

```bash
python3 tools/i18n.py status
```

zeigt je Sprache, wie viele Schlüssel jeder Gruppe (`fw`, `gw`, `iob`, `svg`) und wie viele Dokumente vorhanden sind.
