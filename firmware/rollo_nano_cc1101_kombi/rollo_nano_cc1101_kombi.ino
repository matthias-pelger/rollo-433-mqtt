/*
  Rohrmotor24 433,92 MHz  -  Sender + Empfänger gemeinsam mit CC1101 + RC-Switch
  Arduino Nano (AZ-Nano V3)  |  EIN CC1101-Modul zum Senden UND Empfangen

  Bibliotheken:
    - "SmartRC-CC1101-Driver-Lib" (LSatan)  ->  Bibliotheksverwalter
    - ANGEPASSTE RC-Switch-Bibliothek aus dem Ordner firmware/libraries/RCSwitch
      (40-Bit-Protokoll 13, 64-Bit-Empfangswert)

  !!! Das CC1101 arbeitet mit 3,3 V. Der Nano liefert 5-V-Pegel. !!!
  Leitungen vom Nano zum CC1101 (SCK, MOSI, CSN, GDO0) auf 3,3 V heruntermachen
  (Spannungsteiler 1 kOhm in Reihe + 2 kOhm gegen GND, oder Pegelwandler).
  MISO und GDO2 kommen mit 3,3 V vom CC1101 und koennen direkt an den Nano.

  Verdrahtung CC1101 -> Nano:
    VCC  -> 3V3   (beim Senden mit hoher Leistung besser eigener 3,3-V-Regler)
    GND  -> GND
    SCK  -> D13   (ueber Teiler)
    MISO -> D12
    MOSI -> D11   (ueber Teiler)
    CSN  -> D10   (ueber Teiler)
    GDO0 -> D4    (ueber Teiler)  Dateneingang beim Senden  (TX_PIN)
    GDO2 -> D2    (INT0)          Datenausgang beim Empfangen
  Die Onboard-LED (D13) ist hier die SPI-Clock-Leitung und nicht mehr frei nutzbar.

  Bedienung im Seriellen Monitor (115200 Baud, Zeilenende "Neue Zeile"):
    <kanal> <befehl>   Rollo steuern, z.B. "1 up", "0 stop", "2 down", "3 learn"
                       (up | stop | down | learn, auch hoch/runter/lernen/open/close;
                        Kanal 0 = alle Rollos)
    <kanal> 0x55       beliebiger Rohbefehl (8 Bit hex), z.B. "0 0x55"
    u                  zuletzt empfangene ID der Original-Fernbedienung als Sende-ID
                       uebernehmen (bis zum Reset; dauerhaft: REMOTE_ID_DEFAULT aendern)
    m                  RSSI-Monitor (10 s): zeigt die Feldstaerke - Fernbedienung druecken,
                       steigt der Wert deutlich, kommt das Funksignal an
    s                  Status
    h                  Hilfe

  Meldungen fuer das Raspberry-Pi-Gateway (MQTT):
    - Jeder vom Handsender empfangene Befehl erscheint als Zeile  "RX 0x1234567 0 0x11"
      (ID, Kanal, Befehl). Befehle, die dieser Nano selbst sendet, werden nicht gemeldet.
    - Jeder gesendete Befehl wird mit "OK" oder "ERR: ..." quittiert.

  Funktionsweise:
    - Das CC1101 arbeitet im asynchronen Seriell-Modus mit ASK/OOK, RC-Switch haengt
      wie bei einfachen 433-MHz-Modulen an GDO0 (Senden) bzw. GDO2 (Empfangen).
    - Ein Modul kann nicht gleichzeitig senden und empfangen: Beim Senden wird auf TX
      umgeschaltet und der Empfang abgeschaltet, danach geht es zurueck auf RX.

  Protokoll der Original-Fernbedienung (mit dem Sniffer aufgezeichnet):
    Frame = Init-Impuls + 40 Bit + ca. 11 ms Pause (LOW), mehrfach wiederholt
    Init : ca. 5200 us HIGH, 1650 us LOW
    Bit 0: ca.  330 us HIGH,  765 us LOW
    Bit 1: ca.  690 us HIGH,  400 us LOW
    40 Bit = 28 Bit ID + 4 Bit Kanal + 8 Bit Befehl

  Senden mit RC-Switch (send() max. 32 Bit, Sync NACH den Daten). Je Frame:
      send(0, 0)                    Init-Impuls (nur Sync)
      send(ID+Kanal, 32 Bit)        Sync = Befehls-Bit 7 (wirkt als normales Bit)
      send(Befehl Bit 6..1, 6 Bit)  Sync = Befehls-Bit 0 (wirkt als normales Bit)
      danach ca. 10,5 ms Pause
    Pulslaenge 25 us.

  ----------------------------------------------------------------------------
  English / Englisch
  ----------------------------------------------------------------------------
  Rohrmotor24 433.92 MHz  -  sender + receiver combined with CC1101 + RC-Switch
  Arduino Nano (AZ-Nano V3)  |  ONE CC1101 module for sending AND receiving

  Libraries:
    - "SmartRC-CC1101-Driver-Lib" (LSatan)  ->  library manager
    - ADAPTED RC-Switch library from the folder firmware/libraries/RCSwitch
      (40-bit protocol 13, 64-bit receive value)

  !!! The CC1101 runs at 3.3 V, the Nano outputs 5 V levels. !!!
  Reduce the lines from the Nano to the CC1101 (SCK, MOSI, CSN, GDO0) to 3.3 V (voltage divider
  1 kOhm in series + 2 kOhm to GND, or a level shifter). MISO and GDO2 come with 3.3 V
  from the CC1101 and may go directly to the Nano. Wiring: see the table above.
  The onboard LED (D13) is the SPI clock line here and can no longer be used.

  Serial monitor (115200 baud, line ending "Newline"):
    <channel> <command>   control a shutter, e.g. "1 up", "0 stop", "2 down", "3 learn"
                          (up | stop | down | learn, also hoch/runter/lernen/open/close;
                           channel 0 = all shutters)
    <channel> 0x55        any raw command (8 bit hex), e.g. "0 0x55"
    u                     adopt the last received ID of the original remote as sender ID
                          (until reset; permanent: change REMOTE_ID_DEFAULT)
    m                     RSSI monitor (10 s): shows the field strength - press the remote,
                          if the value rises clearly, the radio signal arrives
    s                     status
    h                     help

  Messages for the Raspberry Pi gateway (MQTT):
    - Every command received from the handheld remote appears as a line  "RX 0x1234567 0 0x11"
      (ID, channel, command). Commands sent by this Nano itself are not reported.
    - Every sent command is acknowledged with "OK" or "ERR: ...".

  How it works:
    - The CC1101 runs in asynchronous serial mode with ASK/OOK. RC-Switch is attached to GDO0
      (transmit) and GDO2 (receive) like a simple 433 MHz module.
    - One module cannot transmit and receive at the same time: for sending it switches to TX and
      receiving is switched off, afterwards it returns to RX.

  Protocol of the original remote (recorded with the sniffer):
    Frame = init pulse + 40 bit + about 11 ms pause (LOW), repeated several times
    Init : about 5200 us HIGH, 1650 us LOW
    Bit 0: about  330 us HIGH,  765 us LOW
    Bit 1: about  690 us HIGH,  400 us LOW
    40 bit = 28 bit ID + 4 bit channel + 8 bit command

  Sending with RC-Switch:
    send() sends at most 32 bit and appends the sync pulse AFTER the data. Per frame:
      send(0, 0)                      init pulse (sync only)
      send(ID+channel, 32 bit)        sync = command bit 7 (acts as a normal bit)
      send(command bit 6..1, 6 bit)   sync = command bit 0 (acts as a normal bit)
      then about 10.5 ms pause
    Pulse length 25 us.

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
#include <ctype.h>

// =====================================================================
//  Einstellungen
// =====================================================================
const uint8_t  TX_PIN = 4;
const uint8_t  RX_INTERRUPT = 0;                 // Interrupt 0 = INT0 = Pin D2
const uint16_t REPEAT_WINDOW_MS = 400;

const float    RF_MHZ = 433.92;
const float    RX_BW_KHZ = 203;                  // Empfangsbandbreite (58 ... 812 kHz)
const int8_t   TX_POWER_DBM = 10;                // -30 ... +10 dBm

const uint32_t REMOTE_ID_DEFAULT = 0x1234567UL;  // 28 Bit Sende-ID: HIER die ID deiner Fernbedienung eintragen (mit Befehl 'u' oder dem Empfaenger-Sketch auslesen)
const uint8_t  REPEATS = 5;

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

RCSwitch rx;     // Empfaenger
RCSwitch tx;     // Sender (eigene Instanz: send() schaltet den Empfang von rx nicht ab)

uint32_t remoteId = REMOTE_ID_DEFAULT;
uint32_t lastRxId = 0;
bool     haveRxId = false;
uint32_t decodedCount = 0;

void rxPoll();   // Vorwaertsdeklaration

// =====================================================================
//  Senden
// =====================================================================
// Funkmodul umschalten
void radioTx() {
  rx.disableReceive();
  ELECHOUSE_cc1101.SetTx();                               // GDO0 wird zum Eingang
  pinMode(TX_PIN, OUTPUT);
  digitalWrite(TX_PIN, LOW);
  delay(5);
}

void radioRx() {
  digitalWrite(TX_PIN, LOW);
  pinMode(TX_PIN, INPUT);                                 // GDO0 ist im Empfang Ausgang -> D4 freigeben
  ELECHOUSE_cc1101.SetRx();
  delay(5);
  rx.enableReceive(RX_INTERRUPT);
}

void sendRollo(uint8_t channel, uint8_t cmd) {
  uint32_t a = (remoteId << 4) | (channel & 0x0F);         // 28 Bit ID + 4 Bit Kanal = 32 Bit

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

void sendCommand(uint8_t channel, uint8_t cmd) {
  radioTx();
  sendRollo(channel, cmd);
  radioRx();
}

void learn(uint8_t channel) {                             // 2x Lernen, dann 1x Hoch
  sendCommand(channel, CMD_LEARN); delay(300);
  sendCommand(channel, CMD_LEARN); delay(300);
  sendCommand(channel, CMD_UP);
}

bool execute(long channel, const char* cmd) {
  if (channel < 0 || channel > 15) return false;
  uint8_t ch = (uint8_t)channel;
  if      (!strcasecmp(cmd, "up")   || !strcasecmp(cmd, "hoch")   || !strcasecmp(cmd, "open"))  sendCommand(ch, CMD_UP);
  else if (!strcasecmp(cmd, "stop"))                                                           sendCommand(ch, CMD_STOP);
  else if (!strcasecmp(cmd, "down") || !strcasecmp(cmd, "runter") || !strcasecmp(cmd, "close")) sendCommand(ch, CMD_DOWN);
  else if (!strcasecmp(cmd, "learn")|| !strcasecmp(cmd, "lernen"))                             learn(ch);
  else if (cmd[0] == '0' && (cmd[1] == 'x' || cmd[1] == 'X'))                                 sendCommand(ch, (uint8_t)strtol(cmd, NULL, 16));   // Rohbefehl, z.B. "0 0x55"
  else return false;
  return true;
}

// =====================================================================
//  Ausgabe
// =====================================================================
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
  lastRxId = id;
  haveRxId = true;

  // Maschinenlesbare Zeile fuer das Raspberry-Pi-Gateway:  RX <ID> <Kanal> <Befehl>
  Serial.print(F("RX ")); printHex(id, 7);
  Serial.print(' '); Serial.print(ch);
  Serial.print(' '); printHex(cmd, 2);
  Serial.println();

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
  Serial.print(F(T_RX_ADOPT));
  printHex(id, 7); Serial.println(F("UL;"));
}

// =====================================================================
//  Empfangsauswertung
// =====================================================================
uint64_t lastFrame = 0;
bool     haveLast = false;
uint32_t lastMs = 0;
uint16_t repeatCount = 0;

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
      repeatCount++;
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

// =====================================================================
//  Serielle Befehle
// =====================================================================
char    line[24];
uint8_t lineLen = 0;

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

void printHelp() {
  Serial.println(F(T_HELP_COMMAND));
  Serial.println(F(T_HELP_KEYS));
}

void handleLine() {
  line[lineLen] = '\0';
  lineLen = 0;

  char* p = line;
  while (*p == ' ') p++;
  if (!*p) return;

  if (isdigit((unsigned char)*p)) {
    char* end;
    long ch = strtol(p, &end, 10);
    while (*end == ' ') end++;
    if (execute(ch, end)) Serial.println(F("OK"));
    else                  Serial.println(F(T_ERR_INVALID));
    return;
  }

  switch (tolower((unsigned char)*p)) {
    case 's':
      Serial.print(F(T_STATUS_FRAMES)); Serial.println(decodedCount);
      Serial.print(F(T_STATUS_SENDER_ID)); printHex(remoteId, 7); Serial.println();
      break;
    case 'm':
      rssiMonitor();
      break;
    case 'u':
      if (haveRxId) {
        remoteId = lastRxId;
        Serial.print(F(T_ADOPT_DONE)); printHex(remoteId, 7);
        Serial.println(F(T_ADOPT_NOTE));
      } else {
        Serial.println(F(T_ADOPT_NONE));
      }
      break;
    default:
      printHelp();
      break;
  }
}

void serialPoll() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (lineLen > 0) handleLine();
    } else if (lineLen < sizeof(line) - 1) {
      line[lineLen++] = c;
    }
  }
}

// =====================================================================
//  Setup / Loop
// =====================================================================
void setup() {
  Serial.begin(115200);

  ELECHOUSE_cc1101.Init();                         // Asynchroner Seriell-Modus (Standard der Bibliothek)
  if (ELECHOUSE_cc1101.getCC1101()) Serial.println(F(T_CC1101_FOUND));
  else Serial.println(F(T_CC1101_MISSING));
  ELECHOUSE_cc1101.setModulation(2);               // 2 = ASK/OOK
  ELECHOUSE_cc1101.setMHZ(RF_MHZ);
  ELECHOUSE_cc1101.setRxBW(RX_BW_KHZ);
  ELECHOUSE_cc1101.setPA(TX_POWER_DBM);

  tx.enableTransmit(TX_PIN);
  tx.setRepeatTransmit(1);                         // Wiederholungen steuern wir selbst

  radioRx();                                       // Empfang einschalten

  Serial.println(F(T_READY_KOMBI));
}

void loop() {
  serialPoll();
  rxPoll();
}
