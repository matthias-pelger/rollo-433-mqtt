# Gateway (Raspberry Pi)

<!-- i18n:languages:begin -->
[Deutsch](../de/gateway.md) · **English**
<!-- i18n:languages:end -->

`gateway/rollo_mqtt_gateway.py` connects the Nano (USB serial) with the MQTT broker. It

- accepts commands via MQTT and passes them on to the Nano,
- publishes the commands of the remote (reported by the Nano as a line `RX 0x… <channel> 0x…`),
- calculates the position of the shutters from the runtime and drives to target positions,
- optionally announces the shutters via Home Assistant discovery.

The topics are listed in [mqtt.md](mqtt.md). All texts of the script exist in several languages, see `ROLLO_LANGUAGE`.

## Requirements

```bash
sudo apt install python3-serial python3-paho-mqtt
```

Or in a virtual environment: `pip install -r gateway/requirements.txt`. The script runs with paho-mqtt 1.x and 2.x. The user it runs as must be in the group `dialout`.

## Configuration

All settings come from a configuration file in the format `KEY=VALUE` (template: [`gateway/rollo-gateway.conf.example.en`](../../gateway/rollo-gateway.conf.example.en)). The systemd service reads it via `EnvironmentFile`. For a manual start:

```bash
python3 rollo_mqtt_gateway.py --config /etc/rollo-gateway.conf
```

Order on conflicts: command line before environment variable (or config file) before default value. Comments go on their own lines starting with `#`, not after a value. Put values containing spaces in quotation marks.

| Variable | Default | Meaning |
|---|---|---|
| `ROLLO_SCRIPT` | – | path to the script (only for the systemd service) |
| `ROLLO_SERIAL_PORT` | `/dev/ttyUSB0` | serial port, better a fixed name from `/dev/serial/by-id/` |
| `ROLLO_BAUD` | `115200` | baud rate |
| `ROLLO_STARTUP_DELAY` | `2.5` | wait after opening the port (the Nano restarts) |
| `ROLLO_REPLY_TIMEOUT` | `4.0` | wait for the Nano's acknowledgement in seconds |
| `MQTT_HOST` | `localhost` | broker address |
| `MQTT_PORT` | `1883` | broker port |
| `MQTT_USER`, `MQTT_PASSWORD` | – | credentials (protect the file with `chmod 600`) |
| `MQTT_CLIENT_ID` | `rollo-gateway` | client ID |
| `ROLLO_BASE_TOPIC` | `rollo` | base topic |
| `ROLLO_REMOTE_ID` | – | ID of your own remote (7 hex digits); signals of other IDs only go to `<base>/foreign` |
| `ROLLO_LANGUAGE` | `de` | language of messages, logs and default names (`de`, `en`, …; see [TRANSLATING.md](TRANSLATING.md)) |
| `ROLLO_CHANNELS` | `0=Alle Rollos;1=Rollo 1;2=Rollo 2` | channels and names for Home Assistant, separated by `;`; an empty name (`1=`) means the default name of the language |
| `ROLLO_GROUP_CHANNELS` | `1,2` | single channels that receive channel 0 and whose position is calculated; empty = off |
| `ROLLO_HA_DISCOVERY` | `true` | Home Assistant discovery |
| `ROLLO_RUNTIME_UP` | `30` | runtime 0 % → 100 % in seconds, common (`28`) or per channel (`1=28,2=31`) |
| `ROLLO_RUNTIME_DOWN` | `30` | runtime 100 % → 0 % in seconds |
| `ROLLO_STOP_LEAD` | `0.03` | send the stop command this many seconds earlier (fine tuning) |
| `ROLLO_POSITION_INTERVAL` | `1.0` | minimum interval of position reports during a run in seconds |
| `ROLLO_POSITION_TOLERANCE` | `1.0` | target counts as reached within this percentage |
| `ROLLO_VERBOSE` | `false` | log all lines from the Nano to the journal |

## Setting up as a service

```bash
sudo cp gateway/rollo-gateway.conf.example.en /etc/rollo-gateway.conf
sudo chmod 600 /etc/rollo-gateway.conf
sudo nano /etc/rollo-gateway.conf
cp gateway/rollo_mqtt_gateway.py ~/rollo_mqtt_gateway.py        # path = ROLLO_SCRIPT
sudo cp gateway/rollo-mqtt-gateway.service /etc/systemd/system/
sudo nano /etc/systemd/system/rollo-mqtt-gateway.service        # adjust User= (see whoami)
sudo systemctl daemon-reload
sudo systemctl enable --now rollo-mqtt-gateway
journalctl -u rollo-mqtt-gateway -f
```

Only `User=` and `SupplementaryGroups=` are in the service file, because systemd does not allow variables there. After every change to the configuration file: `sudo systemctl restart rollo-mqtt-gateway`.

While the service is running it occupies the serial port. To upload a new firmware, stop it with `sudo systemctl stop rollo-mqtt-gateway`.

## Setting up the position calculation

The position is calculated from the time a shutter needs for the whole distance.

1. Measure with a stopwatch how long each shutter takes from fully closed to fully open (`ROLLO_RUNTIME_UP`) and from fully open to fully closed (`ROLLO_RUNTIME_DOWN`). The two directions can differ.
2. Enter the times per channel, e.g. `ROLLO_RUNTIME_UP=1=30,2=32`.
3. Drive each shutter fully open or closed once. Only then is the position known.
4. Test target positions, e.g. `mosquitto_pub -t rollo/1/position/set -m 50`. If the shutter always goes too far, increase `ROLLO_STOP_LEAD`; if it stops too early, decrease it (negative values are possible).

How the gateway decides:

- For a target position it compares target and calculated position and sends `up` or `down`. As soon as the target is reached it sends `stop`.
- Start and stop commands are each timestamped immediately before sending. The delay until the motor reacts largely cancels out.
- A full run to the end stop aligns the position again.
- If the gateway is not running while someone uses the remote, the position drifts. Then drive fully open or closed once.

## Interaction with the Nano

The gateway sends lines like `1 up` or `0 stop` and waits for `OK` (or `ERR: …`; older firmware reports `Fehler …`). Messages from the remote arrive as `RX 0x1234567 0 0x11` (ID, channel, command). All other lines from the Nano (e.g. the readable output) are ignored.

## Security

The script does not listen on a network port, only on the MQTT broker. Anyone with access to the broker can control the shutters: protect the broker with user and password and do not expose it unprotected to the internet. Stored (retained) commands are never executed.
