# Rollo 433 MQTT

<!-- i18n:languages:begin -->
[Deutsch](README.md) · **English**
<!-- i18n:languages:end -->

**Control 433.92 MHz tubular shutter motors via MQTT: with position calculation, target position in percent and capture of the handheld remote.**

[![Tests](https://github.com/matthias-pelger/rollo-433-mqtt/actions/workflows/tests.yml/badge.svg)](https://github.com/matthias-pelger/rollo-433-mqtt/actions/workflows/tests.yml)

An Arduino Nano with a CC1101 radio module speaks the radio protocol of an existing handheld remote. A gateway on the Raspberry Pi connects it via USB to the MQTT broker. This lets you control the shutters from ioBroker, Home Assistant or any other MQTT software, and key presses on the handheld remote are captured as well.

![System overview](docs/images/architecture.en.svg)

## Features

- **Control via MQTT:** up, stop, down for single shutters or all together (channel 0).
- **Target position:** drive a shutter to a percentage (0 % = closed, 100 % = open). The gateway decides on up or down by itself and sends stop at the right time.
- **Position calculation** from the runtime. The position is reported via MQTT, stored and restored after a restart.
- **The handheld remote is listened to:** key presses appear via MQTT, the runs are included in the position.
- **Channel group:** a command on channel 0 is always reported for the single channels as well.
- **ioBroker script** and **Home Assistant discovery**.
- **Documented radio protocol**, [circuit drawings](docs/en/hardware.md) and tests that run without hardware.
- **Multilingual:** messages, logs, sketches, drawings and documentation exist in German and English; more languages can be added ([TRANSLATING.md](docs/en/TRANSLATING.md)).

## Hardware

- Arduino Nano V3 (ATmega328P)
- CC1101 radio module, 433 MHz version (3.3 V)
- Level shifter (TXS0108E or similar) **or** 4 × 1 kΩ + 4 × 2 kΩ as voltage dividers
- Raspberry Pi and MQTT broker (e.g. Mosquitto or the MQTT adapter of ioBroker)

Wiring, pin assignment and power supply: [docs/en/hardware.md](docs/en/hardware.md).

![Wiring with level shifter](docs/images/wiring-level-shifter.en.svg)

> **Caution:** The CC1101 runs on 3.3 V. The signals from the Nano must be reduced to 3.3 V, otherwise the module can be damaged.

## Quick start

1. Build the hardware ([wiring](docs/en/hardware.md)).
2. Install the library **SmartRC-CC1101-Driver-Lib** and add the **adapted RC-Switch library** from [`firmware/libraries/RCSwitch`](firmware/libraries/RCSwitch/README.en.md).
3. Check reception with the sketch `rollo_nano_cc1101_sniffer`, read out the **ID of your remote** with `rollo_nano_cc1101_empfaenger`.
4. Enter the ID in the sketch `rollo_nano_cc1101_kombi` and upload it to the Nano.
5. Set up the gateway on the Raspberry Pi ([gateway](docs/en/gateway.md)).
6. Test:

   ```bash
   mosquitto_pub -t rollo/0/set -m up
   mosquitto_pub -t rollo/1/position/set -m 40
   mosquitto_sub -v -t 'rollo/#'
   ```

The detailed guide is in [docs/en/setup.md](docs/en/setup.md).

## Firmware

| Sketch | Purpose |
|---|---|
| [`rollo_nano_cc1101_kombi`](firmware/rollo_nano_cc1101_kombi) | **main sketch:** sends commands and reports the handheld remote (for the gateway) |
| [`rollo_nano_cc1101_sender`](firmware/rollo_nano_cc1101_sender) | transmit only, control via the serial monitor |
| [`rollo_nano_cc1101_empfaenger`](firmware/rollo_nano_cc1101_empfaenger) | receive only: shows ID, channel and command of the remote |
| [`rollo_nano_cc1101_sniffer`](firmware/rollo_nano_cc1101_sniffer) | diagnostics: field strength, frequency scan, pulse widths of arbitrary signals |

## MQTT in brief

| Topic | Direction | Content |
|---|---|---|
| `rollo/<k>/set` | in | `up`, `stop`, `down` |
| `rollo/<k>/position/set` | in | target position 0 to 100 |
| `rollo/<k>/position` | out | calculated position in percent |
| `rollo/<k>/state` | out | `opening`, `closing`, `stopped`, `open`, `closed` |
| `rollo/<k>/remote` | out | command from the handheld remote |
| `rollo/status` | out | `online` / `offline` |

`<k>` is the channel: 0 = all shutters, 1 and 2 = single shutters. All topics and examples: [docs/en/mqtt.md](docs/en/mqtt.md).

## Repository

```
firmware/     Arduino sketches (Nano + CC1101), adapted RC-Switch library, host tests
gateway/      MQTT gateway for the Raspberry Pi (Python), systemd service, configuration template, tests
iobroker/     ioBroker script and tests
docs/         documentation (de, en) and drawings
i18n/         translation catalogues (de.json, en.json, ...)
tools/        translation tool and drawing generator
```

Documentation: [Hardware](docs/en/hardware.md) · [Radio protocol](docs/en/protocol.md) · [MQTT](docs/en/mqtt.md) · [Gateway](docs/en/gateway.md) · [Setup](docs/en/setup.md) · [Troubleshooting](docs/en/troubleshooting.md) · [Development](docs/en/development.md) · [Translating](docs/en/TRANSLATING.md)

## Tested with

- Arduino Nano (clone AZDeliver AZ-Nano V3, CH340) with CC1101 module (433 MHz)
- Radio tubular motors from Rohrmotor24 with the matching handheld remote, two shutters (channels 1 and 2, channel 0 = both)
- Raspberry Pi with systemd and ioBroker (MQTT adapter)

Not tested with real hardware: Home Assistant discovery (only against Mosquitto) and pairing (`learn`). Other remotes or motors may use a different protocol.

## Notes

- **Security:** The radio protocol has no encryption and no rolling code, recorded signals can be replayed. The broker should be protected with user and password.
- **Entrapment protection:** Automatic runs (target position, schedules) can trap people, animals or objects. The project is no substitute for a safety device. The motors' end stops stay active.
- **Radio:** The 433 MHz band is released for radio applications with limited power and duty cycle. Check the regulations of your country; the transmit power can be lowered with `TX_POWER_DBM`.
- **Position:** It is an estimate from the runtime. A full run to the end stop aligns it.
- **Liability:** Use at your own risk, without warranty (see licence).

## Tests

```bash
sh gateway/tests/run_all.sh          # gateway, with Mosquitto and a simulated Nano
node iobroker/tests/test.js          # ioBroker script
make -C firmware/tests/host          # RC-Switch adaptation and transmit logic
python3 tools/i18n.py check          # translations, generated files, links
```

Details: [docs/en/development.md](docs/en/development.md).

## Licence

[MIT](LICENSE). Exception: the folder `firmware/libraries/RCSwitch` contains an adapted copy of [rc-switch](https://github.com/sui77/rc-switch) under the LGPL 2.1 or later.

## Acknowledgements

- [rc-switch](https://github.com/sui77/rc-switch) by sui77 and contributors
- [SmartRC-CC1101-Driver-Lib](https://github.com/LSatan/SmartRC-CC1101-Driver-Lib) by LSatan (installed as a dependency)
- The impulse came from the description of a Raspberry Pi program for these motors in a forum post. The protocol was then recorded from the own remote and differs in its timings from that description.
