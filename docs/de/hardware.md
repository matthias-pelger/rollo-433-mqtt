# Hardware und Verdrahtung

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/hardware.md)
<!-- i18n:languages:end -->

## Stückliste

| Anzahl | Bauteil | Hinweis |
|---|---|---|
| 1 | Arduino Nano V3 (ATmega328P, CH340), z. B. AZDeliver AZ-Nano V3 | Klone funktionieren; ggf. CH340-Treiber nötig |
| 1 | CC1101-Funkmodul, **433-MHz-Ausführung**, 3,3 V, mit Antenne | es gibt auch 315-, 868- und 915-MHz-Module, die hier nicht passen |
| 1 | 8-Kanal-Pegelwandler (TXS0108E o. ä.) **oder** 4 × 1 kΩ + 4 × 2 kΩ | siehe unten: Variante A oder B |
| 1 | Raspberry Pi mit Netzteil und USB-Kabel zum Nano | jedes Modell mit USB und systemd |
| optional | 3,3-V-Regler (z. B. AMS1117-3.3) mit 10 µF und 100 nF | für das Senden mit voller Leistung |
| – | Jumper-Kabel oder Lochrasterplatine | |

## Wichtig: 3,3 V gegen 5 V

Das CC1101 arbeitet mit **3,3 V**. Der Nano liefert 5-V-Signale. Ohne Pegelanpassung kann das Modul Schaden nehmen.

- **SCK, MOSI, CSN und GDO0** gehen vom Nano zum Modul und müssen auf 3,3 V heruntergesetzt werden.
- **MISO und GDO2** kommen mit 3,3 V vom Modul und können direkt an den Nano. Der ATmega erkennt ab etwa 3 V ein HIGH, das ist knapp, funktioniert aber normalerweise. Bei Aussetzern setzt du für diese beiden Leitungen einen Pegelwandler ein.

## Pinbelegung

| CC1101 | Nano | Richtung | Funktion |
|---|---|---|---|
| VCC | 3V3 | – | Versorgung 3,3 V |
| GND | GND | – | Masse |
| SCK | D13 | Nano → Modul | SPI-Takt |
| SI (MOSI) | D11 | Nano → Modul | SPI-Daten zum Modul |
| SO (MISO) | D12 | Modul → Nano | SPI-Daten vom Modul |
| CSN | D10 | Nano → Modul | SPI-Chip-Select |
| GDO0 | D4 | Nano → Modul | Dateneingang beim Senden (`TX_PIN`) |
| GDO2 | D2 | Modul → Nano | Datenausgang beim Empfangen (Interrupt INT0) |

Die Beschriftung der Module ist nicht einheitlich: SI = MOSI, SO oder GDO1 = MISO, CS = CSN. Prüfe die Pinbelegung deines Moduls.

Die Onboard-LED des Nano hängt an D13 und blinkt daher nur bei SPI-Zugriffen. Sie ist nicht frei nutzbar.

## Variante A: Pegelwandler (empfohlen)

![Verdrahtung mit Pegelwandler](../images/wiring-level-shifter.de.svg)

- Seite A (VCCA) liegt an 3,3 V, Seite B (VCCB) an 5 V. VCCA darf nie höher sein als VCCB.
- **OE** des TXS0108E an 3,3 V legen, sonst sind die Ausgänge abgeschaltet. Manche Module haben dafür schon einen Pull-up.
- Der Wandler muss **bidirektional** sein. Im Kombi-Sketch wechselt GDO0/D4 die Richtung. Ein fest gerichteter Treiber (z. B. 74LVC245) genügt nur für den reinen Sender.
- Module mit BSS138 haben meist nur 4 Kanäle (zwei nötig) und können bei hohem SPI-Takt zu langsam sein.
- Belegt werden 6 von 8 Kanälen, B7 und B8 bleiben frei.

## Variante B: Spannungsteiler (günstig)

![Verdrahtung mit Spannungsteilern](../images/wiring-voltage-dividers.de.svg)

- Je Leitung 1 kΩ in Reihe und 2 kΩ gegen Masse ergibt 5 V × 2/3 = 3,3 V.
- Die Werte klein halten, sonst werden die Flanken für den SPI-Takt zu langsam.
- Für GDO0 sind auch 4,7 kΩ / 10 kΩ möglich (langsames Signal, geringere Last, etwa 3,4 V).
- MISO und GDO2 **nicht** über einen Teiler führen, das würde das Signal zusätzlich schwächen.
- Teiler werden nur für die vier Leitungen vom Nano zum Modul benötigt: SCK, MOSI, CSN, GDO0.

## Welcher Sketch braucht welche Leitungen?

| Sketch | Benötigte Leitungen |
|---|---|
| `rollo_nano_cc1101_kombi` | alle sechs Signale |
| `rollo_nano_cc1101_sender` | SCK, MOSI, MISO, CSN, GDO0 |
| `rollo_nano_cc1101_empfaenger` | SCK, MOSI, MISO, CSN, GDO2 |
| `rollo_nano_cc1101_sniffer` | SCK, MOSI, MISO, CSN, GDO2 |

## Stromversorgung

Der 3V3-Pin eines Nano-Klons wird vom CH340-Chip gespeist und liefert nur wenig Strom. Beim Empfangen reicht das. Beim Senden mit 10 dBm zieht das Modul mehr; dann ist ein eigener 3,3-V-Regler sicherer (Eingang an 5 V des Nano, Ausgang an VCC des Moduls und VCCA des Wandlers, Masse gemeinsam). Mit `TX_POWER_DBM` lässt sich die Sendeleistung senken.

## Antenne und Aufstellung

- Das Modul braucht eine Antenne: der mitgelieferte Draht/die Spirale oder ein gestreckter Draht von 17,3 cm (Viertelwellenlänge bei 433,92 MHz).
- Modul nicht direkt neben dem Nano und dem USB-Kabel platzieren, das verschlechtert den Empfang.
- Beim Testen die Fernbedienung nah ans Modul halten (0,5 bis 2 m).
