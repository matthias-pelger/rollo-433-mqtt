# Hardware and wiring

<!-- i18n:languages:begin -->
[Deutsch](../de/hardware.md) · **English**
<!-- i18n:languages:end -->

## Parts list

| Qty | Part | Note |
|---|---|---|
| 1 | Arduino Nano V3 (ATmega328P, CH340), e.g. AZDeliver AZ-Nano V3 | clones work; a CH340 driver may be needed |
| 1 | CC1101 radio module, **433 MHz version**, 3.3 V, with antenna | 315, 868 and 915 MHz modules exist too and do not fit here |
| 1 | 8-channel level shifter (TXS0108E or similar) **or** 4 × 1 kΩ + 4 × 2 kΩ | see below: option A or B |
| 1 | Raspberry Pi with power supply and USB cable to the Nano | any model with USB and systemd |
| optional | 3.3 V regulator (e.g. AMS1117-3.3) with 10 µF and 100 nF | for transmitting at full power |
| – | jumper wires or perfboard | |

## Important: 3.3 V versus 5 V

The CC1101 runs on **3.3 V**. The Nano outputs 5 V signals. Without level adaptation the module can be damaged.

- **SCK, MOSI, CSN and GDO0** go from the Nano to the module and must be reduced to 3.3 V.
- **MISO and GDO2** come from the module at 3.3 V and can go straight to the Nano. The ATmega detects HIGH from about 3 V, which is marginal but normally works. If you get dropouts, use a level shifter for these two lines as well.

## Pin assignment

| CC1101 | Nano | Direction | Function |
|---|---|---|---|
| VCC | 3V3 | – | 3.3 V supply |
| GND | GND | – | ground |
| SCK | D13 | Nano → module | SPI clock |
| SI (MOSI) | D11 | Nano → module | SPI data to the module |
| SO (MISO) | D12 | module → Nano | SPI data from the module |
| CSN | D10 | Nano → module | SPI chip select |
| GDO0 | D4 | Nano → module | data input when transmitting (`TX_PIN`) |
| GDO2 | D2 | module → Nano | data output when receiving (interrupt INT0) |

Module labels are not uniform: SI = MOSI, SO or GDO1 = MISO, CS = CSN. Check the pinout of your module.

The Nano's on-board LED is connected to D13 and therefore only blinks during SPI access. It cannot be used freely.

## Option A: level shifter (recommended)

![Wiring with level shifter](../images/wiring-level-shifter.en.svg)

- Side A (VCCA) is connected to 3.3 V, side B (VCCB) to 5 V. VCCA must never be higher than VCCB.
- Connect **OE** of the TXS0108E to 3.3 V, otherwise the outputs are switched off. Some modules already have a pull-up for this.
- The shifter must be **bidirectional**. In the combined sketch GDO0/D4 changes direction. A fixed-direction driver (e.g. 74LVC245) is only sufficient for a pure transmitter.
- Modules with BSS138 usually have only 4 channels (two are needed) and can be too slow at a high SPI clock.
- 6 of 8 channels are used, B7 and B8 stay free.

## Option B: voltage dividers (cheap)

![Wiring with voltage dividers](../images/wiring-voltage-dividers.en.svg)

- 1 kΩ in series and 2 kΩ to ground per line gives 5 V × 2/3 = 3.3 V.
- Keep the values small, otherwise the edges become too slow for the SPI clock.
- For GDO0, 4.7 kΩ / 10 kΩ also works (slow signal, lower load, about 3.4 V).
- Do **not** route MISO and GDO2 through a divider, that would weaken the signal further.
- Dividers are only needed for the four lines from the Nano to the module: SCK, MOSI, CSN, GDO0.

## Which sketch needs which lines?

| Sketch | Required lines |
|---|---|
| `rollo_nano_cc1101_kombi` | all six signals |
| `rollo_nano_cc1101_sender` | SCK, MOSI, MISO, CSN, GDO0 |
| `rollo_nano_cc1101_empfaenger` | SCK, MOSI, MISO, CSN, GDO2 |
| `rollo_nano_cc1101_sniffer` | SCK, MOSI, MISO, CSN, GDO2 |

## Power supply

The 3V3 pin of a Nano clone is fed by the CH340 chip and supplies only little current. That is enough for receiving. When transmitting at 10 dBm the module draws more; then a separate 3.3 V regulator is safer (input from the Nano's 5 V, output to the module's VCC and the shifter's VCCA, common ground). `TX_POWER_DBM` lowers the transmit power.

## Antenna and placement

- The module needs an antenna: the supplied wire/spiral or a straight wire of 17.3 cm (quarter wavelength at 433.92 MHz).
- Do not place the module directly next to the Nano and the USB cable, it degrades reception.
- When testing, hold the remote close to the module (0.5 to 2 m).
