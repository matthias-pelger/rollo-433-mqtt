# MQTT interface

<!-- i18n:languages:begin -->
[Deutsch](../de/mqtt.md) · **English**
<!-- i18n:languages:end -->

The gateway (`gateway/rollo_mqtt_gateway.py`) accepts commands via MQTT and publishes states and remote events. The base topic is `rollo` by default (`ROLLO_BASE_TOPIC`). `<k>` stands for the channel: `0` = all shutters, `1` and `2` = single shutters.

## Topics

| Topic | Direction | Stored (retained) | Content |
|---|---|---|---|
| `rollo/<k>/set` | in | no (ignored) | command: `up`, `stop`, `down` (also `open`, `close`, `hoch`, `runter`), case-insensitive |
| `rollo/<k>/position/set` | in | no (ignored) | target position 0 to 100 (percent open) |
| `rollo/<k>/position` | out | yes | current calculated position 0 to 100 (integer) |
| `rollo/<k>/state` | out | yes | `opening`, `closing`, `stopped`, `open`, `closed` |
| `rollo/<k>/remote` | out | no | command triggered with the **remote** (`up`, `stop`, `down`, otherwise `0xNN`; the follow-up codes `0x1E`/`0x3C` are not reported) |
| `rollo/<k>/last` | out | yes | JSON of the last executed command (see below) |
| `rollo/foreign` | out | no | JSON of a signal with a foreign ID (only if `ROLLO_REMOTE_ID` is set) |
| `rollo/error` | out | no | JSON with an error message |
| `rollo/status` | out | yes | `online` or `offline` (last will; `offline` also when the Nano is disconnected) |

### Example messages

`rollo/1/last`:

```json
{"command": "up", "source": "remote", "time": "2026-12-10T12:00:00+0100"}
```

`source` is `mqtt` (sent by the gateway), `remote` (handheld remote) or `auto` (automatic stop at a target position). For single channels `"via_channel": 0` is added if the command came through channel 0.

`rollo/error`:

```json
{"channel": 1, "code": "position_unknown", "error": "position unknown - drive the shutter fully open or closed once"}
```

`code` is language-independent and meant for automations, `error` is the text in the configured language (`ROLLO_LANGUAGE`). Codes: `invalid_command`, `invalid_position`, `position_unavailable`, `position_unknown`, `nano_not_connected`, `write_error`, `no_reply`, `nano_error`.

`rollo/foreign`:

```json
{"id": "7654321", "channel": 0, "command": "up", "code": "0x11", "time": "2026-12-10T12:00:00+0100"}
```

## Channel 0 (all shutters)

- A command on channel 0 (via MQTT or the remote) is **always reported on the single channels as well** (`ROLLO_GROUP_CHANNELS`, default `1,2`): state, position and `last` apply to 0, 1 and 2.
- For remote commands on channel 0 the command also appears on `rollo/1/remote` and `rollo/2/remote`. Automations on a single channel therefore also trigger when "all" is pressed.
- `rollo/0/position` is the mean of the single channels, `rollo/0/state` the common state (`opening` if at least one shutter is opening, and so on).
- The gateway drives target positions on channel 0 for each shutter individually (via channels 1 and 2, each with its own stop).

## Position

- The position is calculated from the runtime (see [gateway](gateway.md)). It is an estimate, not a measurement.
- After the first start it is **unknown** until the shutter has been driven fully open or closed once. Until then intermediate targets are rejected with a message on `rollo/error`; fully open (100) and fully closed (0) always work.
- A target of 0 or 100 always sends `down` or `up` and thereby aligns the calculated position at the end stop.
- A new target during a run reverses if necessary. A manual `up`, `down` or `stop` aborts a run to a target.
- Runs made with the remote are included in the calculation.
- After a restart the gateway reads the last stored position back from `rollo/<k>/position`.

## Examples (Mosquitto command line)

```bash
# open shutter 1, stop shutter 2, close both
mosquitto_pub -t rollo/1/set -m up
mosquitto_pub -t rollo/2/set -m stop
mosquitto_pub -t rollo/0/set -m down

# drive shutter 1 to 40 % (the gateway decides on up/down and sends stop)
mosquitto_pub -t rollo/1/position/set -m 40

# read everything, including the remote events
mosquitto_sub -v -t 'rollo/#'
```

## Home Assistant

With `ROLLO_HA_DISCOVERY=true` (default) the gateway announces the channels via MQTT discovery as shutters (`cover`, device class `shutter`), with buttons for open, close, stop and a position slider. The names come from `ROLLO_CHANNELS` (without an entry, the default names of the language `ROLLO_LANGUAGE`). If a name changes, the old entity stays in Home Assistant until you delete it.

> The discovery messages were tested against Mosquitto, but not with a real Home Assistant installation.

## ioBroker

The script [`iobroker/rollo_mqtt.js`](../../iobroker/rollo_mqtt.js) creates data points under `0_userdata.0.Rollo`, sends their changes via MQTT and mirrors position, state and remote commands back. Setup and data points are described at the top of the file and in the [setup guide](setup.md).
