# RC-Switch (angepasst für Funk-Rohrmotoren)

<!-- i18n:languages:begin -->
**Deutsch** · [English](README.en.md)
<!-- i18n:languages:end -->

Diese Bibliothek ist eine **angepasste Kopie von [rc-switch 2.6.4](https://github.com/sui77/rc-switch)** von Suat Özgür (sui77) und Mitwirkenden. Sie wird für das 40-Bit-Funkprotokoll der Rohrmotor-Handsender gebraucht (siehe [Protokoll](../../../docs/de/protocol.md)).

**Lizenz:** GNU Lesser General Public License 2.1 oder neuer (siehe [LICENSE.txt](LICENSE.txt) und die Hinweise im Kopf der Quelldateien). Die Änderungen sind im Quelltext mit `ANGEPASST` markiert und im Patch `rohrmotor24.patch` zusammengefasst.

## Warum eine Anpassung?

Das Protokoll passt nicht in die Grenzen der Original-Bibliothek:

- `send()` sendet höchstens 32 Bit, das Protokoll hat 40.
- Der Empfang arbeitet mit höchstens 67 Flanken und einem 32-Bit-Wert.
- Der Empfang kennt nur die fest eingebauten Protokolle.
- Der Handsender sendet nach dem Init-Impuls (≈ 5,2 ms HIGH) und den 40 Bit eine Pause von ≈ 11 ms. Die Original-Bibliothek zählt beides als Trennstelle und findet nie zwei gleich lange.

## Änderungen

| Änderung | Datei |
|---|---|
| `RCSWITCH_MAX_CHANGES` von 67 auf 100 | `RCSwitch.h` |
| Empfangswert (`nReceivedValue`, `getReceivedValue()`) mit 64 Bit statt 32 Bit | `RCSwitch.h`, `RCSwitch.cpp` |
| Neues Protokoll Nr. 13 in der Protokolltabelle | `RCSwitch.cpp` |
| Eigene Auswertung für Protokoll 13 in `receiveProtocol()` (Init, 40 Bit, Pause) | `RCSwitch.cpp` |
| In `handleInterrupt()` wird nur noch Protokoll 13 ausgewertet | `RCSwitch.cpp` |
| Trennstelle (`nSeparationLimit`) von 4300 auf 8000 µs | `RCSwitch.cpp` |
| Toleranz beim Vergleich der Pausen von 200 auf 1500 µs | `RCSwitch.cpp` |

**Folge:** Mit dieser Version werden andere 433-MHz-Geräte (Funksteckdosen usw.) **nicht mehr empfangen**. Das Senden mit den eingebauten Protokollen funktioniert unverändert. Für andere Projekte nimm die Original-Bibliothek.

## Installation

- **Arduino IDE:** Diesen Ordner nach `Arduino/libraries/RCSwitch` kopieren. Eine vorhandene Bibliothek `rc-switch` vorher entfernen oder umbenennen.
- **PlatformIO:** Diesen Ordner nach `lib/RCSwitch/` im Projekt kopieren und `rc-switch` nicht in `lib_deps` eintragen.

## Patch auf das Original anwenden

Im Ordner der Original-Bibliothek (Version 2.6.4):

```bash
patch -p1 < rohrmotor24.patch
```

Das Ergebnis ist identisch mit den Dateien in diesem Ordner.
