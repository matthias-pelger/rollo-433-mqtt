# Troubleshooting

<!-- i18n:languages:begin -->
[Deutsch](../de/troubleshooting.md) · **English**
<!-- i18n:languages:end -->

## Nano and upload

**`avrdude: stk500_getsync(): not in sync: resp=0x15`**
Usually the wrong board is selected. For the Nano with ATmega328P use `board = nanoatmega328` in PlatformIO (not `nanoatmega168`). If that does not work, try `nanoatmega328new` or "ATmega328P (Old Bootloader)" in the Arduino IDE. Also check the driver (CH340) and that no other program occupies the port.

**`CC1101 not found`** (German: `CC1101 nicht gefunden`)
Check wiring and the 3.3 V supply: SCK D13, MISO D12, MOSI D11, CSN D10. With a level shifter connect the **OE pin to 3.3 V**. SCK, MOSI and CSN must have 3.3 V at the module, and MISO must lead back to the Nano.

## No reception from the remote

1. Use the sniffer and the command `m` to check whether the field strength rises when a key is pressed. If not: antenna, distance (0.5 to 2 m), battery of the remote, module variant (433 MHz).
2. Search the transmit frequency with `f` and a pressed key. If it is far from 433.92 MHz (e.g. at 868 MHz), the module does not fit.
3. If the field strength rises but the receiver sketch shows nothing: look at the pulse widths with the sniffer and compare them with [protocol.md](protocol.md).
4. The **adapted** RC-Switch library must be installed. The original version decodes nothing.
5. At least 3 frames per key press are needed. Very short key presses can be too few.

## The shutter does not react to commands

- Is the ID (`REMOTE_ID_DEFAULT`) correct? It must be the ID of the remote the motors are paired with. With `u` you take over the last received ID.
- Are channel and command correct? Try `0 up` and `0 stop`.
- Check antenna and distance. Test at 1 to 2 m at first. With `REPEATS` (default 5) you can increase the repetitions.
- When transmitting the module draws more current: check the 3.3 V supply, if necessary use a separate regulator or lower `TX_POWER_DBM`.
- Check the wiring of GDO0 (D4). With level shifters the line must be bidirectional.

## Gateway

**`Failed to determine user credentials: No such process`**
The service file contains a user that does not exist (`User=pi`). Enter your user with `whoami`, then `sudo systemctl daemon-reload` and restart.

**The service does not start or does not find the script**
`ROLLO_SCRIPT` in `/etc/rollo-gateway.conf` must point to the path of the script. The script must be readable for the user.

**`Serial port … not available`** (German: `Serielle Schnittstelle … nicht verfügbar`)
The user is not in the group `dialout` (the service sets it itself, a manual start does not), the port has a different name (`ls /dev/serial/by-id/`) or another program occupies it (close the serial monitor, stop the service when uploading).

**The Nano restarts on every access**
That happens when a program opens the port. The gateway keeps it open permanently. After opening it waits `ROLLO_STARTUP_DELAY` seconds.

**No reply from the Nano**
Is the combined sketch running (not the sniffer)? Is the baud rate right (115200)? With `ROLLO_VERBOSE=true` you see all lines from the Nano in the journal.

**No MQTT connection**
Check `MQTT_HOST`, `MQTT_PORT` and the credentials, and look at `journalctl -u rollo-mqtt-gateway -f`. The gateway reconnects by itself as soon as the broker is reachable.

## MQTT and smart home

- If no commands arrive, the base topic often does not match (`ROLLO_BASE_TOPIC` in the gateway, `baseTopic` in the ioBroker script). `mosquitto_sub -v -t '#'` shows what arrives.
- Stored (retained) messages on `…/set` and `…/position/set` are ignored. Send commands without the retain flag.
- **ioBroker:** As a client the adapter must subscribe to `rollo/#`. Switch off "Store only on change", otherwise repeated identical remote commands are not reported again.
- `gatewayOnline` or `rollo/status` shows whether the gateway is running and reaches the Nano.

## Position

**`position unknown - drive the shutter fully open or closed once`** (code `position_unknown`)
After the first start, or if nothing was ever stored, the position is unknown. Drive the shutter fully open or closed once.

**The target position is not hit exactly**
Check the runtimes (`ROLLO_RUNTIME_UP` and `ROLLO_RUNTIME_DOWN`, measure both directions separately). If the shutter always goes too far, increase `ROLLO_STOP_LEAD`; if it stops too early, decrease it.

**The position drifts over time**
The position is an estimate. It drifts especially after runs with the remote while the gateway was not running. A full run to the end stop aligns it again.
