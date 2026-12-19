# Setup

<!-- i18n:languages:begin -->
[Deutsch](../de/setup.md) · **English**
<!-- i18n:languages:end -->

Step by step from assembly to control via MQTT.

## 1. Build the hardware

Wire the Nano to the CC1101 as described in [hardware.md](hardware.md), with a level shifter or voltage dividers. **The module must not be operated directly with 5 V signals.**

## 2. Prepare the software for the Nano

### Arduino IDE

1. Select board **Arduino Nano**, processor **ATmega328P**. If the upload fails, take **ATmega328P (Old Bootloader)**.
2. Install the library **SmartRC-CC1101-Driver-Lib** (by LSatan) with the library manager.
3. Copy the folder [`firmware/libraries/RCSwitch`](../../firmware/libraries/RCSwitch/README.en.md) into your Arduino libraries directory (`Arduino/libraries/`). Remove or rename an already installed `rc-switch` library first: the original version does not decode the protocol.
4. Set the serial monitor to **115200 baud** and line ending **Newline**.

### PlatformIO

Example `platformio.ini` (untested, if in doubt take the settings of your working project; the library name in `lib_deps` may differ):

```ini
[env:nanoatmega328]
platform = atmelavr
board = nanoatmega328
framework = arduino
monitor_speed = 115200
lib_deps = LSatan/SmartRC-CC1101-Driver-Lib
```

Copy the adapted library to `lib/RCSwitch/` in the project and the sketch to `src/main.ino`. Do not add `rc-switch` to `lib_deps`. The board `nanoatmega328` is important; with `nanoatmega168` the upload fails with "not in sync".

## 3. Test reception

1. Upload the sketch `firmware/rollo_nano_cc1101_sniffer`.
2. Enter `m` in the serial monitor and press the remote close to the module. If the field strength rises clearly (e.g. from −95 to −50 dBm), the radio signal arrives. With `f` and a pressed key you find the transmit frequency.
3. If you press a key for about 1 second, the sniffer prints the pulse widths. Compare them with [protocol.md](protocol.md).

## 4. Read out the remote's ID

1. Upload the sketch `firmware/rollo_nano_cc1101_empfaenger`.
2. Press all keys on the remote. The sketch shows ID, channel and command, e.g. `ID = 0x1234567`.
3. Note the ID. With this ID the motors already paired with the remote also react to the Nano, no new pairing is needed.

## 5. Upload the combined sketch

1. In `firmware/rollo_nano_cc1101_kombi/rollo_nano_cc1101_kombi.ino` enter the ID at `REMOTE_ID_DEFAULT` (28 bits, e.g. `0x1234567UL`). Alternatively enter `u` in the serial monitor, then the last received ID is used until the next reset.
2. Upload the sketch and test it in the serial monitor:

| Input | Effect |
|---|---|
| `0 up`, `0 stop`, `0 down` | all shutters up, stop, down |
| `1 up`, `2 down` | single shutters |
| `0 0x55` | any raw command (hex) |
| `u` | use the last received ID as transmit ID |
| `m` | show field strength for 10 s |
| `s`, `h` | status, help |

The sketch receives the remote's signals at the same time and displays them. When sending it briefly switches to TX.

If the shutter does not react, see [troubleshooting](troubleshooting.md).

## 6. Gateway on the Raspberry Pi

Plug the Nano into the Raspberry Pi via USB and set up the gateway, see [gateway.md](gateway.md): create the configuration file, measure and enter the runtimes, start the service.

Test:

```bash
mosquitto_pub -t rollo/0/set -m up
mosquitto_sub -v -t 'rollo/#'
```

When you press the remote, the events appear on `rollo/…/remote`. Set the language of the messages with `ROLLO_LANGUAGE`, for the sketches with `#define ROLLO_LANG_EN` (see [TRANSLATING.md](TRANSLATING.md)).

## 7. Connect your smart home

### ioBroker

1. Set up the MQTT adapter: as **broker** (the gateway connects to ioBroker) or as **client** on the same broker as the gateway with the subscribe pattern `rollo/#`. In client mode switch off "Store only on change", otherwise the same remote command is not reported again.
2. Create a new script in the JavaScript adapter, paste the content of [`iobroker/rollo_mqtt.js`](../../iobroker/rollo_mqtt.js) and adjust `CONFIG` (and `LANGUAGE` if needed) at the top.
3. The script creates data points per channel under `0_userdata.0.Rollo` (buttons `up`, `stop`, `down`, `command`, position `level`, `state`, `moving`, `remote` and others).

### Home Assistant

With the MQTT integration enabled, the shutters appear automatically via discovery. See [mqtt.md](mqtt.md).

## 8. Calibrate the runtimes

Measure the runtimes, enter them and drive each shutter fully open or closed once. Target positions then work. Details in [gateway.md](gateway.md#setting-up-the-position-calculation).
