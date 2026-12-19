/*
  Rohrmotor24 433,92-MHz-Sender mit CC1101 + RC-Switch  -  Arduino Nano (AZ-Nano V3)

  Bibliotheken:
    - "SmartRC-CC1101-Driver-Lib" (LSatan)  ->  Bibliotheksverwalter
    - "RC-Switch" (Original 2.6.4 oder die angepasste Version aus dem Ordner RCSwitch)

  !!! Das CC1101 arbeitet mit 3,3 V. Der Nano liefert 5-V-Pegel. !!!
  Die Leitungen vom Nano zum CC1101 (SCK, MOSI, CSN, GDO0) muessen auf 3,3 V
  heruntergeteilt werden (z.B. Spannungsteiler 1 kOhm in Reihe + 2 kOhm gegen GND,
  oder ein Pegelwandler). MISO und GDO2 kommen mit 3,3 V vom CC1101 und koennen
  direkt an den Nano.

  Verdrahtung CC1101 -> Nano:
    VCC  -> 3V3 (Nano-Pin 3V3; bei Senden mit hoher Leistung besser eigener 3,3-V-Regler)
    GND  -> GND
    SCK  -> D13   (ueber Teiler)
    MISO -> D12
    MOSI -> D11   (ueber Teiler)
    CSN  -> D10   (ueber Teiler)
    GDO0 -> D4    (ueber Teiler)   = Dateneingang beim Senden (TX_PIN)
  Hinweis: D13 ist die SPI-Clock-Leitung, die Onboard-LED blinkt dadurch nur bei SPI-Zugriffen.

  Funktionsweise: CC1101 im asynchronen Seriell-Modus mit ASK/OOK. RC-Switch erzeugt
  die Pulse und schaltet sie ueber GDO0 auf den Traeger (wie ein 433-MHz-Sendemodul).

  Protokoll der Original-Fernbedienung (mit dem Sniffer aufgezeichnet):
    Frame = Init-Impuls + 40 Bit + ca. 11 ms Pause (LOW), mehrfach wiederholt
    Init : ca. 5200 us HIGH, 1650 us LOW
    Bit 0: ca.  330 us HIGH,  765 us LOW
    Bit 1: ca.  690 us HIGH,  400 us LOW
    40 Bit = 28 Bit ID + 4 Bit Kanal + 8 Bit Befehl

  Wie wird das mit RC-Switch gesendet?
    send() sendet max. 32 Bit und haengt den Sync-Impuls HINTER die Daten. Je Frame:
      send(0, 0)                    Init-Impuls (nur Sync)
      send(ID+Kanal, 32 Bit)        Sync = Befehls-Bit 7 (wirkt als normales Bit)
      send(Befehl Bit 6..1, 6 Bit)  Sync = Befehls-Bit 0 (wirkt als normales Bit)
      danach ca. 10,5 ms Pause
    Pulslaenge 25 us.

  Bedienung im Seriellen Monitor (115200 Baud, Zeilenende "Neue Zeile"):
    <kanal> <befehl>   z.B. "1 up", "0 stop", "2 down", "3 learn"
                       (up | stop | down | learn, auch hoch/runter/lernen/open/close;
                        Kanal 0 = alle Rollos, 1..15 einzeln)
    <kanal> 0x55       beliebiger Rohbefehl (8 Bit hex), z.B. "0 0x55"

  ----------------------------------------------------------------------------
  English / Englisch
  ----------------------------------------------------------------------------
  Rohrmotor24 433.92 MHz sender with CC1101 + RC-Switch  -  Arduino Nano (AZ-Nano V3)

  Libraries:
    - "SmartRC-CC1101-Driver-Lib" (LSatan)  ->  library manager
    - "RC-Switch" (original 2.6.4 or the adapted version from the folder firmware/libraries/RCSwitch)

  !!! The CC1101 runs at 3.3 V, the Nano outputs 5 V levels. !!!
  Reduce the lines from the Nano to the CC1101 (SCK, MOSI, CSN, GDO0) to 3.3 V (voltage divider
  1 kOhm in series + 2 kOhm to GND, or a level shifter). MISO and GDO2 come with 3.3 V
  from the CC1101 and may go directly to the Nano. Wiring: see the table above.
  Note: D13 is the SPI clock line, so the onboard LED only blinks on SPI access.

  How it works: CC1101 in asynchronous serial mode with ASK/OOK. RC-Switch generates the pulses and
  switches the carrier through GDO0 (like a 433 MHz transmitter module).

  Protocol of the original remote (recorded with the sniffer):
    Frame = init pulse + 40 bit + about 11 ms pause (LOW), repeated several times
    Init : about 5200 us HIGH, 1650 us LOW
    Bit 0: about  330 us HIGH,  765 us LOW
    Bit 1: about  690 us HIGH,  400 us LOW
    40 bit = 28 bit ID + 4 bit channel + 8 bit command

  How is this sent with RC-Switch?
    send() sends at most 32 bit and appends the sync pulse AFTER the data. Per frame:
      send(0, 0)                      init pulse (sync only)
      send(ID+channel, 32 bit)        sync = command bit 7 (acts as a normal bit)
      send(command bit 6..1, 6 bit)   sync = command bit 0 (acts as a normal bit)
      then about 10.5 ms pause
    Pulse length 25 us.

  Serial monitor (115200 baud, line ending "Newline"):
    <channel> <command>   e.g. "1 up", "0 stop", "2 down", "3 learn"
                          (up | stop | down | learn, also hoch/runter/lernen/open/close;
                           channel 0 = all shutters, 1..15 single)
    <channel> 0x55        any raw command (8 bit hex), e.g. "0 0x55"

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
#include <string.h>
#include <stdlib.h>

// ---------- Einstellungen ----------
const uint8_t  TX_PIN    = 4;             // GDO0 des CC1101
const float    RF_MHZ    = 433.92;
const int8_t   TX_POWER_DBM = 10;         // -30 ... +10 dBm
const uint32_t REMOTE_ID = 0x1234567UL;   // 28 Bit Sende-ID: HIER die ID deiner Fernbedienung eintragen (mit dem Empfaenger-Sketch auslesen)
const uint8_t  REPEATS   = 5;             // Wiederholungen pro Befehl

// Befehle (8 Bit)
const uint8_t CMD_UP    = 0b00010001;
const uint8_t CMD_STOP  = 0b01010101;
const uint8_t CMD_DOWN  = 0b00110011;
const uint8_t CMD_LEARN = 0b11001100;
// 0x1E / 0x3C: Folgecodes, die die Fernbedienung nach Hoch/Runter automatisch mitsendet (hier nur zur Anzeige beim Empfang)

// Pulsformen in Vielfachen von 25 us (gemessen an der Original-Fernbedienung)
const uint16_t PULSE_US = 25;
const RCSwitch::HighLow HL_INIT = {208, 66};   // 5200 us HIGH / 1650 us LOW
const RCSwitch::HighLow HL_ZERO = {13, 31};    //  325 us HIGH /  775 us LOW
const RCSwitch::HighLow HL_ONE  = {28, 16};    //  700 us HIGH /  400 us LOW

RCSwitch tx;

// ---------- Senden ----------
void sendRollo(uint8_t channel, uint8_t cmd) {
  uint32_t a = (REMOTE_ID << 4) | (channel & 0x0F);         // 28 Bit ID + 4 Bit Kanal = 32 Bit

  RCSwitch::Protocol pInit = {PULSE_US, HL_INIT, HL_ZERO, HL_ONE, false};
  RCSwitch::Protocol pA = pInit;
  pA.syncFactor = (cmd & 0x80) ? HL_ONE : HL_ZERO;        // Sync von send(a, 32) = Befehls-Bit 7
  RCSwitch::Protocol pB = pInit;
  pB.syncFactor = (cmd & 0x01) ? HL_ONE : HL_ZERO;        // Sync von send(b, 6)  = Befehls-Bit 0

  digitalWrite(TX_PIN, LOW);
  delay(10);

  for (uint8_t r = 0; r < REPEATS; r++) {
    tx.setProtocol(pInit); tx.send(0, 0);                 // Init-Impuls 5200/1650 us
    tx.setProtocol(pA);    tx.send(a, 32);                // ID + Kanal + Befehls-Bit 7
    tx.setProtocol(pB);    tx.send((cmd >> 1) & 0x3F, 6); // Befehls-Bits 6..1 + Befehls-Bit 0
    delay(10); delayMicroseconds(500);                    // Pause (LOW), mit Bit 0 zusammen ca. 11 ms
  }

  digitalWrite(TX_PIN, LOW);
  delay(10);
}

void learn(uint8_t channel) {                             // 2x Lernen, dann 1x Hoch
  sendRollo(channel, CMD_LEARN); delay(300);
  sendRollo(channel, CMD_LEARN); delay(300);
  sendRollo(channel, CMD_UP);
}

bool execute(long channel, const char* cmd) {
  if (channel < 0 || channel > 15) return false;
  uint8_t ch = (uint8_t)channel;
  if      (!strcasecmp(cmd, "up")   || !strcasecmp(cmd, "hoch")   || !strcasecmp(cmd, "open"))  sendRollo(ch, CMD_UP);
  else if (!strcasecmp(cmd, "stop"))                                                           sendRollo(ch, CMD_STOP);
  else if (!strcasecmp(cmd, "down") || !strcasecmp(cmd, "runter") || !strcasecmp(cmd, "close")) sendRollo(ch, CMD_DOWN);
  else if (!strcasecmp(cmd, "learn")|| !strcasecmp(cmd, "lernen"))                             learn(ch);
  else if (cmd[0] == '0' && (cmd[1] == 'x' || cmd[1] == 'X'))                                 sendRollo(ch, (uint8_t)strtol(cmd, NULL, 16));   // Rohbefehl, z.B. "0 0x55"
  else return false;
  return true;
}

// ---------- Serielle Befehle ----------
char    line[24];
uint8_t lineLen = 0;

void handleLine() {
  line[lineLen] = '\0';
  lineLen = 0;

  char* end;
  long ch = strtol(line, &end, 10);
  if (end == line) { Serial.println(F(T_ERR_FORMAT)); return; }
  while (*end == ' ') end++;

  if (execute(ch, end)) Serial.println(F("OK"));
  else                  Serial.println(F(T_ERR_INVALID));
}

void setup() {
  Serial.begin(115200);

  ELECHOUSE_cc1101.Init();                      // Asynchroner Seriell-Modus (Standard der Bibliothek)
  if (ELECHOUSE_cc1101.getCC1101()) Serial.println(F(T_CC1101_FOUND));
  else Serial.println(F(T_CC1101_MISSING));
  ELECHOUSE_cc1101.setModulation(2);            // 2 = ASK/OOK
  ELECHOUSE_cc1101.setMHZ(RF_MHZ);
  ELECHOUSE_cc1101.setPA(TX_POWER_DBM);
  ELECHOUSE_cc1101.SetTx();
  delay(5);

  tx.enableTransmit(TX_PIN);
  tx.setRepeatTransmit(1);                      // Wiederholungen steuern wir selbst
  digitalWrite(TX_PIN, LOW);

  Serial.println(F(T_READY_SENDER));
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (lineLen > 0) handleLine();
    } else if (lineLen < sizeof(line) - 1) {
      line[lineLen++] = c;
    }
  }
}
