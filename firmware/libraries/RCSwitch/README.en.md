# RC-Switch (adapted for radio tubular motors)

<!-- i18n:languages:begin -->
[Deutsch](README.md) · **English**
<!-- i18n:languages:end -->

This library is an **adapted copy of [rc-switch 2.6.4](https://github.com/sui77/rc-switch)** by Suat Özgür (sui77) and contributors. It is needed for the 40-bit radio protocol of the tubular motor remotes (see [protocol](../../../docs/en/protocol.md)).

**Licence:** GNU Lesser General Public License 2.1 or later (see [LICENSE.txt](LICENSE.txt) and the notes at the top of the source files). The changes are marked with `ANGEPASST` in the source and summarised in the patch `rohrmotor24.patch`.

## Why an adaptation?

The protocol does not fit into the limits of the original library:

- `send()` sends at most 32 bits, the protocol has 40.
- Reception works with at most 67 edges and a 32-bit value.
- Reception only knows the built-in protocols.
- After the init pulse (≈ 5.2 ms HIGH) and the 40 bits the remote sends a pause of ≈ 11 ms. The original library counts both as separators and never finds two of equal length.

## Changes

| Change | File |
|---|---|
| `RCSWITCH_MAX_CHANGES` from 67 to 100 | `RCSwitch.h` |
| Received value (`nReceivedValue`, `getReceivedValue()`) with 64 bits instead of 32 bits | `RCSwitch.h`, `RCSwitch.cpp` |
| New protocol no. 13 in the protocol table | `RCSwitch.cpp` |
| Own decoding for protocol 13 in `receiveProtocol()` (init, 40 bits, pause) | `RCSwitch.cpp` |
| `handleInterrupt()` now only evaluates protocol 13 | `RCSwitch.cpp` |
| Separation limit (`nSeparationLimit`) from 4300 to 8000 µs | `RCSwitch.cpp` |
| Tolerance when comparing the pauses from 200 to 1500 µs | `RCSwitch.cpp` |

**Consequence:** With this version other 433 MHz devices (radio sockets etc.) are **no longer received**. Sending with the built-in protocols works unchanged. For other projects use the original library.

## Installation

- **Arduino IDE:** Copy this folder to `Arduino/libraries/RCSwitch`. Remove or rename an existing `rc-switch` library first.
- **PlatformIO:** Copy this folder to `lib/RCSwitch/` in the project and do not add `rc-switch` to `lib_deps`.

## Applying the patch to the original

In the folder of the original library (version 2.6.4):

```bash
patch -p1 < rohrmotor24.patch
```

The result is identical to the files in this folder.
