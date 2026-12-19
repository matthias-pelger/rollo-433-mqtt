# Radio protocol

<!-- i18n:languages:begin -->
[Deutsch](../de/protocol.md) · **English**
<!-- i18n:languages:end -->

The protocol was recorded from an existing handheld remote for radio tubular motors (433.92 MHz, OOK) with the sniffer sketch and tested with the motors. It is not an officially documented standard, other remotes may differ.

![Radio protocol](../images/protocol.en.svg)

## Frame

A frame consists of:

1. **Init pulse:** approx. 5200 µs HIGH, approx. 1650 µs LOW
2. **40 bits** (each a HIGH and a LOW part)
3. **Pause** of approx. 11 ms (LOW, 10.8 to 11.3 ms measured); it replaces the LOW part of the last bit

| Element | HIGH | LOW |
|---|---|---|
| Init | ≈ 5200 µs | ≈ 1650 µs |
| Bit 0 | ≈ 330 µs | ≈ 765 µs |
| Bit 1 | ≈ 690 µs | ≈ 400 µs |

The bit period is about 1090 µs for both bit values. A bit is 1 if its HIGH part is longer than about 500 µs.

## Meaning of the 40 bits

The most significant bit is sent first.

| Bits | Length | Content |
|---|---|---|
| 39 … 12 | 28 bits | ID of the remote (fixed, different per device) |
| 11 … 8 | 4 bits | channel: `0` = all shutters, `1`, `2`, … = single shutters |
| 7 … 0 | 8 bits | command |

### Commands

| Code | Meaning | Source |
|---|---|---|
| `0x11` | up | measured, tested on the motor |
| `0x55` | stop | measured, tested on the motor |
| `0x33` | down | measured, tested on the motor |
| `0x1E` | follow-up code after up | measured; the remote sends it automatically after every up |
| `0x3C` | follow-up code after down | measured; the remote sends it automatically after every down |
| `0xCC` | learn | taken from a third-party description, **not tested** |

For `0x1E` and `0x3C` the lower half of the code is inverted compared to `0x11` and `0x33`. They are not commands of their own and not a "hold": the remote sends them by itself after every up or down, even on a short key press. The gateway ignores them so they are not reported as an additional remote command.

### Example

Frame with the example ID `0x1234567`, channel 0, command up (`0x11`):

```
ID      0001 0010 0011 0100 0101 0110 0111
Channel 0000
Command 0001 0001
```

As a 40-bit value: `0x1234567011`.

## Repetitions

The transmitter (this firmware) sends every command 5 times in a row, each with init pulse and pause. The remote sends several frames per key press.

## Sending with RC-Switch

`send()` of the RC-Switch library sends at most 32 bits and appends the sync pulse **after** the data. The protocol needs 40 bits and the init pulse **before** the data. The firmware solves this with three calls per frame (pulse length 25 µs):

| Call | Data | Sync pulse (is sent as well) |
|---|---|---|
| `send(0, 0)` | none | init pulse |
| `send(ID<<4 \| channel, 32)` | 28-bit ID + 4-bit channel | command bit 7 (acts as a normal bit) |
| `send((command>>1) & 0x3F, 6)` | command bits 6 … 1 | command bit 0 (acts as a normal bit) |

After that follows a pause of approx. 10.5 ms. On the wire this produces exactly the sequence init + 40 bits + pause.

## Receiving

Reception uses the RC-Switch decoder (interrupt on GDO2), adapted for this protocol (see [library](../../firmware/libraries/RCSwitch/README.en.md)). RC-Switch only decodes after two pauses of equal length have arrived. At least 3 frames per key press are therefore needed.

## CC1101 settings

| Setting | Value |
|---|---|
| Mode | asynchronous serial mode (data output on GDO0/GDO2) |
| Modulation | ASK/OOK |
| Frequency | 433.92 MHz |
| Receive bandwidth | 203 kHz |
| Transmit power | 10 dBm (adjustable) |

## Security

The protocol has no encryption and no rolling code: anyone who records a signal can replay it. The control is therefore not meant as access protection.

## Reading out your own remote

1. Load the sketch `rollo_nano_cc1101_sniffer` and use `m` or `f` to check that the signal arrives and on which frequency it is.
2. Look at the pulse widths with the sniffer and compare them with the table above.
3. Load the sketch `rollo_nano_cc1101_empfaenger` and press the keys: it shows ID, channel and command.
