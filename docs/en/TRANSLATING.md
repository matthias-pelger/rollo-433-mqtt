# Translating

<!-- i18n:languages:begin -->
[Deutsch](../de/TRANSLATING.md) · **English**
<!-- i18n:languages:end -->

All texts of the project (sketch messages, gateway messages and logs, ioBroker data point names, drawings, documentation) are maintained in **one place per language**. German (`de`) and English (`en`) are included. This page describes how to correct texts or add a language.

## Where do texts live?

| What | Source | Language selection |
|---|---|---|
| Sketch messages (serial monitor) | `i18n/<code>.json`, keys `fw.*` | `#define ROLLO_LANG_EN` in the sketch (default: German) |
| Gateway messages, logs, default names | `i18n/<code>.json`, keys `gw.*` | `ROLLO_LANGUAGE=en` in the configuration file or `--language en` |
| ioBroker script (names, logs) | `i18n/<code>.json`, keys `iob.*` | `const LANGUAGE = 'en';` at the top of the script |
| Drawings | `i18n/<code>.json`, keys `svg.*` | file `docs/images/<name>.<code>.svg` |
| Documentation | `docs/<code>/*.md`, `README.<code>.md` | language switch at the top of each page |

German is the default in the firmware, the gateway and the ioBroker script, so existing installations keep their language. English is the reference of the catalogue: texts missing in a language fall back to English.

## Changing a text

1. Edit the text in `i18n/<code>.json` (flat keys, one line per text). Placeholders like `{port}` must be kept in every language.
2. Regenerate the derived files and check:

   ```bash
   python3 tools/i18n.py build
   python3 tools/i18n.py check
   ```

3. Commit the catalogue **and** the generated files (`rollo_i18n.h`, the text blocks between the markers in `rollo_mqtt_gateway.py` and `rollo_mqtt.js`, the SVG files). `check` reports generated files that are out of date.

Sketch texts must be plain ASCII (no umlauts), because the serial monitor and the AVR fonts differ. Replies of the Nano to the gateway start with `ERR:` (keys `fw.err.*`); the gateway also accepts the old German prefix `Fehler`.

## Adding a new key

1. Use the key in the code: `t('gw.…')` in the gateway, `t('iob.…')` in the ioBroker script, `T('svg.…')` in `tools/make_svgs.py`, `T_FW_…` macros in the sketches (the macro is derived from the key, e.g. `fw.err.invalid` becomes `T_FW_ERR_INVALID`).
2. Add the key to **every** catalogue (`de.json`, `en.json`, further languages).
3. Run `build` and `check`. `check` finds missing keys, keys used in code but not in the catalogue, keys never used, differing placeholders and hard-coded texts in the sketches.

## Adding a language

```bash
python3 tools/i18n.py new-language fr Français
```

This creates `i18n/fr.json` (a copy of the English texts as a starting point) and copies the documents to `docs/fr/`, `README.fr.md`, `firmware/libraries/RCSwitch/README.fr.md` and `gateway/rollo-gateway.conf.example.fr`. Then:

1. Translate `i18n/fr.json` (including `meta.language_name`).
2. Translate the copied documents. `check` compares headings, code blocks, table rows, images and links with the reference and reports differences, so an outdated translation is noticed.
3. Run `build` and `check`. The language switch at the top of every document and the drawings `docs/images/*.fr.svg` are generated.
4. Use the language: `#define ROLLO_LANG_FR` in the sketches, `ROLLO_LANGUAGE=fr` for the gateway, `LANGUAGE = 'fr'` for ioBroker.

## Checking progress

```bash
python3 tools/i18n.py status
```

shows for each language how many keys of each group (`fw`, `gw`, `iob`, `svg`) and how many documents exist.
