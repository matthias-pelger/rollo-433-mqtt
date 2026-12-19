/*
  Rohrmotor24 433,92-MHz-Empfänger mit CC1101 + RC-Switch  -  Arduino Nano (AZ-Nano V3)

  Bibliotheken:
    - "SmartRC-CC1101-Driver-Lib" (LSatan)  ->  Bibliotheksverwalter
    - ANGEPASSTE RC-Switch-Bibliothek aus dem Ordner firmware/libraries/RCSwitch
      (40-Bit-Protokoll 13, 64-Bit-Empfangswert). Mit der Original-Bibliothek
      wird nichts dekodiert!

  !!! Das CC1101 arbeitet mit 3,3 V. Der Nano liefert 5-V-Pegel. !!!
  Leitungen vom Nano zum CC1101 (SCK, MOSI, CSN) auf 3,3 V heruntermachen
  (Spannungsteiler 1 kOhm in Reihe + 2 kOhm gegen GND, oder Pegelwandler).
  MISO und GDO2 kommen mit 3,3 V vom CC1101 und koennen direkt an den Nano.

  Verdrahtung CC1101 -> Nano:
    VCC  -> 3V3
    GND  -> GND
    SCK  -> D13   (ueber Teiler)
    MISO -> D12
    MOSI -> D11   (ueber Teiler)
    CSN  -> D10   (ueber Teiler)
    GDO2 -> D2    (INT0)  = Datenausgang beim Empfangen (RX)
    GDO0 -> frei (fuer den reinen Empfaenger nicht noetig)
  Antenne: beim Modul beiliegende 433-MHz-Antenne (Spirale/Draht 17,3 cm) anschliessen.

  Zeigt im Seriellen Monitor (115200 Baud) ID (28 Bit), Kanal (4 Bit) und
  Befehl (8 Bit) der Original-Fernbedienung an.

  Hinweise:
    - Das Protokoll der Fernbedienung (Init 5200/1650 us, 40 Bit, ca. 11 ms Pause) wertet
      die angepasste Bibliothek mit einer eigenen Routine aus (Protokoll 13).
    - RC-Switch wertet erst aus, wenn zwei Pausen im gleichen Abstand eingetroffen sind.
      Es sind also mindestens 3 Frames pro Tastendruck noetig.
    - Befehl "m" im Seriellen Monitor: zeigt ca. 10 s lang die Feldstaerke (RSSI).
      Fernbedienung druecken - steigt der Wert deutlich (z.B. von -95 auf -50 dBm),
      kommt das Funksignal an. Damit laesst sich Empfang und Frequenz pruefen.

  ----------------------------------------------------------------------------
  English / Englisch
  ----------------------------------------------------------------------------
  Rohrmotor24 433.92 MHz receiver with CC1101 + RC-Switch  -  Arduino Nano (AZ-Nano V3)

  Libraries:
    - "SmartRC-CC1101-Driver-Lib" (LSatan)  ->  library manager
    - ADAPTED RC-Switch library from the folder firmware/libraries/RCSwitch
      (40-bit protocol 13, 64-bit receive value). With the original library nothing is decoded!

  !!! The CC1101 runs at 3.3 V, the Nano outputs 5 V levels. !!!
  Reduce the lines from the Nano to the CC1101 (SCK, MOSI, CSN) to 3.3 V (voltage divider
  1 kOhm in series + 2 kOhm to GND, or a level shifter). MISO and GDO2 come with 3.3 V
  from the CC1101 and may go directly to the Nano. Wiring: see the table above.
  Wiring: GDO2 -> D2 (INT0) = data output when receiving (RX); GDO0 is not needed for the receiver.
  Antenna: connect the 433 MHz antenna supplied with the module (spiral/wire 17.3 cm).

  Shows ID (28 bit), channel (4 bit) and command (8 bit) of the original remote in the serial
  monitor (115200 baud).

  Notes:
    - The protocol of the remote (init 5200/1650 us, 40 bit, about 11 ms pause) is evaluated by the
      adapted library with its own routine (protocol 13).
    - RC-Switch only evaluates once two pauses of the same length have arrived. At least 3 frames
      per key press are therefore needed.
    - Command "m" in the serial monitor: shows the field strength (RSSI) for about 10 s. Press the
      remote - if the value rises clearly (e.g. from -95 to -50 dBm), the radio signal arrives.
      This lets you check reception and frequency.

  Language of the messages: see the #define ROLLO_LANG_EN below.
*/

#include <Arduino.h>

// Sprache der Meldungen / language of the messages: Standard Deutsch. Fuer Englisch die naechste Zeile aktivieren
// (oder Build-Flag -DROLLO_LANG_EN) / default German. For English uncomment the next line (or use the build flag -DROLLO_LANG_EN)
// #define ROLLO_LANG_EN
#include "rollo_i18n.h"
#include <SPI.h>
#include <ELECHOUSE_CC1101_SRC_DRV.h>
#include <RCSwitch.h>

// ---------- Einstellungen ----------
const uint8_t  RX_INTERRUPT = 0;          // Interrupt 0 = INT0 = Pin D2 (GDO2)
const float    RF_MHZ = 433.92;
const float    RX_BW_KHZ = 203;           // Empfangsbandbreite (58 ... 812 kHz)
const uint16_t REPEAT_WINDOW_MS = 400;    // Wiederholungen zusammenfassen

RCSwitch rx;

// ---------- Ausgabe ----------
void printCommandName(uint8_t cmd) {
  switch (cmd) {
    case 0b00010001: Serial.print(F(T_CMD_UP)); break;
    case 0b01010101: Serial.print(F(T_CMD_STOP)); break;
    case 0b00110011: Serial.print(F(T_CMD_DOWN)); break;
    case 0b11001100: Serial.print(F(T_CMD_LEARN)); break;
    case 0b00011110: Serial.print(F(T_CMD_UP_HOLD)); break;
    case 0b00111100: Serial.print(F(T_CMD_DOWN_HOLD)); break;
    default:         Serial.print(F(T_CMD_UNKNOWN)); break;
  }
}

void printHex(uint32_t v, uint8_t digits) {
  Serial.print(F("0x"));
  for (int8_t i = digits - 1; i >= 0; i--) {
    Serial.print((uint8_t)((v >> (i * 4)) & 0x0F), HEX);
  }
}

void printBits(uint64_t v, uint8_t from, uint8_t count) {
  for (int8_t i = from + count - 1; i >= from; i--) {
    Serial.print((uint8_t)((v >> i) & 1));
    if (i > from && (i - from) % 4 == 0) Serial.print(' ');
  }
}

void printFrame(uint64_t f) {
  uint32_t id  = (uint32_t)(f >> 12) & 0x0FFFFFFFUL;
  uint8_t  ch  = (uint8_t)(f >> 8) & 0x0F;
  uint8_t  cmd = (uint8_t)(f & 0xFF);

  Serial.println();
  Serial.println(F(T_RX_TITLE));
  Serial.print(F(T_RX_ID)); printBits(f, 12, 28);
  Serial.print(F("  = ")); printHex(id, 7); Serial.println();
  Serial.print(F(T_RX_CHANNEL)); printBits(f, 8, 4);
  Serial.print(F("  = ")); Serial.print(ch);
  if (ch == 0) Serial.print(F(T_RX_ALL_SHUTTERS));
  Serial.println();
  Serial.print(F(T_RX_COMMAND)); printBits(f, 0, 8);
  Serial.print(F("  = ")); printHex(cmd, 2);
  Serial.print(F("  -> ")); printCommandName(cmd); Serial.println();

  Serial.print(F(T_RX_BITS));
  for (int8_t i = 39; i >= 0; i--) {
    Serial.print((uint8_t)((f >> i) & 1));
    if (i == 12 || i == 8) Serial.print(F(" / "));
    else if (i > 0) Serial.print(' ');
  }
  Serial.println();
  Serial.print(F(T_RX_USE_SENDER));
  printHex(id, 7); Serial.println(F("UL;"));
}

// ---------- Empfangsauswertung ----------
uint64_t lastFrame = 0;
bool     haveLast = false;
uint32_t lastMs = 0;
uint16_t repeatCount = 0;
uint32_t decodedCount = 0;

void rxPoll() {
  uint64_t v = 0;
  unsigned int bits = 0;
  bool got = false;

  noInterrupts();                          // 64-Bit-Wert atomar lesen
  if (rx.available()) {
    v = rx.getReceivedValue();
    bits = rx.getReceivedBitlength();
    rx.resetAvailable();
    got = true;
  }
  interrupts();

  if (got && bits == 40) {
    decodedCount++;
    uint32_t now = millis();
    if (haveLast && v == lastFrame && (now - lastMs) < REPEAT_WINDOW_MS) {
      repeatCount++;                       // gleiche Wiederholung, nicht erneut ausgeben
    } else {
      printFrame(v);
      repeatCount = 0;
    }
    lastFrame = v;
    haveLast = true;
    lastMs = now;
  }

  if (haveLast && repeatCount > 0 && (millis() - lastMs) > REPEAT_WINDOW_MS) {
    Serial.print(F("(+ "));
    Serial.print(repeatCount);
    Serial.println(F(T_RX_REPEATS_SUFFIX));
    repeatCount = 0;
  }
}

// ---------- RSSI-Monitor ----------
void rssiMonitor() {
  Serial.println(F(T_RSSI_START));
  int peak = -200;
  uint32_t t0 = millis(), tPrint = t0;
  while (millis() - t0 < 10000UL) {
    int r = ELECHOUSE_cc1101.getRssi();
    if (r > peak) peak = r;
    rxPoll();                                // Dekodierung laeuft weiter
    if (millis() - tPrint >= 250) {
      tPrint = millis();
      Serial.print(F(T_RSSI_MAX)); Serial.print(peak); Serial.print(F(" dBm  "));
      int bars = (peak + 100) / 4;           // -100 dBm = 0 Balken
      if (bars < 0) bars = 0;
      if (bars > 20) bars = 20;
      for (int i = 0; i < bars; i++) Serial.print('#');
      Serial.println();
      peak = -200;
    }
  }
  Serial.println(F(T_RSSI_DONE));
}

// ---------- Setup / Loop ----------
void setup() {
  Serial.begin(115200);

  ELECHOUSE_cc1101.Init();                      // Asynchroner Seriell-Modus (Standard der Bibliothek)
  if (ELECHOUSE_cc1101.getCC1101()) Serial.println(F(T_CC1101_FOUND));
  else Serial.println(F(T_CC1101_MISSING));
  ELECHOUSE_cc1101.setModulation(2);            // 2 = ASK/OOK
  ELECHOUSE_cc1101.setMHZ(RF_MHZ);
  ELECHOUSE_cc1101.setRxBW(RX_BW_KHZ);
  ELECHOUSE_cc1101.SetRx();

  rx.enableReceive(RX_INTERRUPT);
  Serial.println(F(T_READY_RECEIVER));
  Serial.println(F(T_READY_RECEIVER_HINT));
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'm' || c == 'M') rssiMonitor();
  }
  rxPoll();
}
