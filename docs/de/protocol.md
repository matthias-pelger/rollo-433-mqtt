# Funkprotokoll

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/protocol.md)
<!-- i18n:languages:end -->

Das Protokoll wurde an einem vorhandenen Handsender für Funk-Rohrmotoren (433,92 MHz, OOK) mit dem Sniffer-Sketch aufgezeichnet und mit den Motoren getestet. Es ist kein offiziell dokumentierter Standard, andere Handsender können abweichen.

![Funkprotokoll](../images/protocol.de.svg)

## Frame

Ein Frame besteht aus:

1. **Init-Impuls:** ca. 5200 µs HIGH, ca. 1650 µs LOW
2. **40 Bit** (jeweils ein HIGH- und ein LOW-Teil)
3. **Pause** von ca. 11 ms (LOW, 10,8 bis 11,3 ms gemessen); sie ersetzt den LOW-Teil des letzten Bits

| Element | HIGH | LOW |
|---|---|---|
| Init | ≈ 5200 µs | ≈ 1650 µs |
| Bit 0 | ≈ 330 µs | ≈ 765 µs |
| Bit 1 | ≈ 690 µs | ≈ 400 µs |

Der Bit-Takt beträgt bei beiden Bitwerten rund 1090 µs. Ein Bit ist 1, wenn der HIGH-Teil länger als etwa 500 µs ist.

## Bedeutung der 40 Bit

Das höchstwertige Bit wird zuerst gesendet.

| Bits | Länge | Inhalt |
|---|---|---|
| 39 … 12 | 28 Bit | ID des Handsenders (fest, je Gerät verschieden) |
| 11 … 8 | 4 Bit | Kanal: `0` = alle Rollos, `1`, `2`, … = einzelne Rollos |
| 7 … 0 | 8 Bit | Befehl |

### Befehle

| Code | Bedeutung | Quelle |
|---|---|---|
| `0x11` | hoch | gemessen, am Motor getestet |
| `0x55` | stop | gemessen, am Motor getestet |
| `0x33` | runter | gemessen, am Motor getestet |
| `0x1E` | Folgecode nach hoch | gemessen; sendet der Handsender nach jedem Hoch automatisch mit |
| `0x3C` | Folgecode nach runter | gemessen; sendet der Handsender nach jedem Runter automatisch mit |
| `0xCC` | lernen | aus einer fremden Beschreibung übernommen, **nicht getestet** |

Bei `0x1E` und `0x3C` ist die untere Hälfte des Codes gegenüber `0x11` bzw. `0x33` invertiert. Es sind keine eigenen Befehle und kein „Halten“: Der Handsender sendet sie nach jedem Hoch bzw. Runter von selbst, auch bei kurzem Tastendruck. Das Gateway ignoriert sie, damit sie nicht als zusätzlicher Handsender-Befehl gemeldet werden.

### Beispiel

Frame mit der Beispiel-ID `0x1234567`, Kanal 0, Befehl hoch (`0x11`):

```
ID      0001 0010 0011 0100 0101 0110 0111
Kanal   0000
Befehl  0001 0001
```

Als 40-Bit-Wert: `0x1234567011`.

## Wiederholungen

Der Sender (diese Firmware) schickt jeden Befehl 5-mal hintereinander, jeweils mit Init-Impuls und Pause. Der Handsender sendet beim Tastendruck mehrere Frames.

## Senden mit RC-Switch

`send()` der Bibliothek RC-Switch sendet höchstens 32 Bit und hängt den Sync-Impuls **hinter** die Daten. Das Protokoll braucht aber 40 Bit und den Init-Impuls **vor** den Daten. Die Firmware löst das mit drei Aufrufen je Frame (Pulslänge 25 µs):

| Aufruf | Daten | Sync-Impuls (wird mitgesendet) |
|---|---|---|
| `send(0, 0)` | keine | Init-Impuls |
| `send(ID<<4 \| Kanal, 32)` | 28 Bit ID + 4 Bit Kanal | Befehls-Bit 7 (wirkt als normales Bit) |
| `send((Befehl>>1) & 0x3F, 6)` | Befehls-Bits 6 … 1 | Befehls-Bit 0 (wirkt als normales Bit) |

Danach folgen ca. 10,5 ms Pause. Auf dem Draht entsteht exakt die Folge Init + 40 Bit + Pause.

## Empfang

Der Empfang nutzt die Auswertung von RC-Switch (Interrupt auf GDO2), das für dieses Protokoll angepasst wurde (siehe [Bibliothek](../../firmware/libraries/RCSwitch/README.md)). RC-Switch wertet erst aus, wenn zwei Pausen im gleichen Abstand eingetroffen sind. Pro Tastendruck sind daher mindestens 3 Frames nötig.

## CC1101-Einstellungen

| Einstellung | Wert |
|---|---|
| Betriebsart | asynchroner Seriell-Modus (Datenausgabe auf GDO0/GDO2) |
| Modulation | ASK/OOK |
| Frequenz | 433,92 MHz |
| Empfangsbandbreite | 203 kHz |
| Sendeleistung | 10 dBm (einstellbar) |

## Sicherheit

Das Protokoll hat keine Verschlüsselung und keinen Wechselcode: Wer ein Signal mitschneidet, kann es wiederholen. Die Steuerung ist deshalb nicht als Zugangsschutz gedacht.

## Eigenen Handsender auslesen

1. Sketch `rollo_nano_cc1101_sniffer` laden und mit `m` bzw. `f` prüfen, ob das Signal ankommt und auf welcher Frequenz es liegt.
2. Mit dem Sniffer die Pulsbreiten ansehen und mit der Tabelle oben vergleichen.
3. Sketch `rollo_nano_cc1101_empfaenger` laden und die Tasten drücken: Er zeigt ID, Kanal und Befehl an.
