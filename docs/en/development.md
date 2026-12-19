# Development

<!-- i18n:languages:begin -->
[Deutsch](../de/development.md) · **English**
<!-- i18n:languages:end -->

## Repository layout

| Folder | Content |
|---|---|
| `firmware/` | Arduino sketches for the Nano (combined, sender, receiver, sniffer) |
| `firmware/libraries/RCSwitch/` | adapted RC-Switch library (with patch and licence) |
| `firmware/tests/host/` | test of the library and the transmit logic on the PC |
| `gateway/` | MQTT gateway for the Raspberry Pi (Python), service file, configuration template |
| `gateway/tests/` | integration tests with a real broker and a simulated Nano |
| `iobroker/` | ioBroker script and tests |
| `docs/de/`, `docs/en/` | documentation per language |
| `docs/images/` | drawings (one SVG file per language, generated) |
| `i18n/` | translation catalogues (`de.json`, `en.json`, …) |
| `tools/` | `i18n.py` (translation tool), `make_svgs.py` (drawings) |

## Running the tests

All tests run without hardware.

```bash
# gateway (needs mosquitto, python3-paho-mqtt, python3-serial)
sh gateway/tests/run_all.sh

# ioBroker script (needs Node.js)
node iobroker/tests/test.js

# RC-Switch adaptation and transmit logic (needs g++ and make)
make -C firmware/tests/host

# translations, generated files, links
python3 tools/i18n.py check
```

The tests also run automatically in GitHub Actions (`.github/workflows/tests.yml`).

- **Gateway tests:** `test_events_groups.py` (commands, remote, channel group, last will), `test_position.py` (position model, target positions, reversal), `test_config.py` (configuration), `test_language.py` (languages and error codes). With `NANO_DELAY=0.4` the simulated Nano answers only after the transmit time, like the real one.
- **ioBroker test:** It works with a replica of the JavaScript adapter's functions (`iobroker/tests/harness.js`), not with a real ioBroker.
- **Host test:** `test_rcswitch.cpp` contains a **copy** of the transmit logic of the combined sketch. Change both together.
- **Sketches:** They are not compiled automatically and must be tested on real hardware.

## Drawings and translations

Texts live in `i18n/<language>.json`. The drawings (`docs/images/*.<language>.svg`), the sketch texts (`rollo_i18n.h`) and the text blocks in the gateway and the ioBroker script are generated from them:

```bash
python3 tools/i18n.py build    # update generated files
python3 tools/i18n.py check    # check completeness and consistency
python3 tools/i18n.py status   # overview per language
```

Details: [TRANSLATING.md](TRANSLATING.md).

## Known limits and ideas

- The position is an estimate from the runtime (no feedback from the motor).
- The remote's follow-up codes `0x1E`/`0x3C` are ignored; their exact meaning for the motor is unknown.
- Pairing (`learn`, `0xCC`) comes from a third-party description and is untested.
- The position model only knows the channels from `ROLLO_GROUP_CHANNELS`.
- Home Assistant discovery is not tested with a real installation.
- Possible extensions: more channels, scenes, a reference run at startup, MQTT with TLS.
