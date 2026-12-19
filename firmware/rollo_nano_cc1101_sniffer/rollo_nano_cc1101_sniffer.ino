/*
  433-MHz-Sniffer fuer Arduino Nano (ATmega328P) + CC1101
  Zweck: herausfinden, WAS die Fernbedienung wirklich sendet - unabhaengig vom Protokoll.
  Kein RC-Switch noetig.

  Bibliothek: "SmartRC-CC1101-Driver-Lib" (LSatan) -> Bibliotheksverwalter

  !!! Das CC1101 arbeitet mit 3,3 V. Der Nano liefert 5-V-Pegel. !!!
  Leitungen vom Nano zum CC1101 (SCK, MOSI, CSN) auf 3,3 V heruntermachen
  (Spannungsteiler 1 kOhm in Reihe + 2 kOhm gegen GND, oder Pegelwandler).
  MISO und GDO2 kommen mit 3,3 V vom CC1101 und koennen direkt an den Nano.

  Verdrahtung CC1101 -> Nano:
    VCC -> 3V3,  GND -> GND
    SCK -> D13 (Teiler),  MISO -> D12,  MOSI -> D11 (Teiler),  CSN -> D10 (Teiler)
    GDO2 -> D2 (INT0)  = demodulierte Daten

  Bedienung (Seriell 115200 Baud, Zeilenende "Neue Zeile"):
    m  -> RSSI-Monitor (10 s): Feldstaerke in dBm. Fernbedienung druecken: steigt der
          Wert deutlich (z.B. von -95 auf -50 dBm), kommt ein Funksignal an.
    f  -> Frequenzscan 433,3 ... 434,5 MHz: Taste an der Fernbedienung GEDRUECKT HALTEN.
          Zeigt, auf welcher Frequenz die Fernbedienung wirklich sendet.
    s  -> Status: Flanken/s (Rauschpegel), Anzahl erfasster Signale
    h  -> Hilfe

  Funktionsweise (Pulsaufzeichnung):
    - Warten auf einen langen Puls (>= GAP_MIN_US), dann werden die naechsten
      RAW_N Pulsdauern aufgezeichnet.
    - Zu kurze Pulse (< GLITCH_US) sind Rauschen und verwerfen die Aufnahme.
    - Ausgabe: alle Pulsdauern (H = HIGH, L = LOW, in us) und eine Auswertung der
      haeufigsten Pulsbreiten (Cluster).

  Zum Vergleich - gemessene Werte eines Handsenders (siehe docs/de/protocol.md):
    Init  H5200 L1650,  Bit 0: H330 L765,  Bit 1: H690 L400,  40 Bit pro Frame, Pause ca. 11000 us

  ----------------------------------------------------------------------------
  English / Englisch
  ----------------------------------------------------------------------------
  433 MHz sniffer for Arduino Nano (ATmega328P) + CC1101
  Purpose: find out WHAT the remote really sends - independent of the protocol. No RC-Switch needed.

  Library: "SmartRC-CC1101-Driver-Lib" (LSatan) -> library manager

  !!! The CC1101 runs at 3.3 V, the Nano outputs 5 V levels. !!!
  Reduce the lines from the Nano to the CC1101 (SCK, MOSI, CSN) to 3.3 V (voltage divider
  1 kOhm in series + 2 kOhm to GND, or a level shifter). MISO and GDO2 come with 3.3 V
  from the CC1101 and may go directly to the Nano. Wiring: see the table above.
  Wiring: GDO2 -> D2 (INT0) = demodulated data.

  Control (serial 115200 baud, line ending "Newline"):
    m  -> RSSI monitor (10 s): field strength in dBm. Press the remote: if the value rises clearly
          (e.g. from -95 to -50 dBm), a radio signal arrives.
    f  -> frequency scan 433.3 ... 434.5 MHz: HOLD DOWN a key on the remote.
          Shows on which frequency the remote really transmits.
    s  -> status: edges/s (noise level), number of recorded signals
    h  -> help

  How it works (pulse recording):
    - Wait for a long pulse (>= GAP_MIN_US), then record the next RAW_N pulse durations.
    - Pulses that are too short (< GLITCH_US) are noise and discard the recording.
    - Output: all pulse durations (H = HIGH, L = LOW, in us) and an evaluation of the most
      common pulse widths (clusters).

  For comparison - measured values of a handheld remote (see docs/en/protocol.md):
    Init  H5200 L1650,  Bit 0: H330 L765,  Bit 1: H690 L400,  40 bit per frame, pause about 11000 us

  Language of the messages: see the #define ROLLO_LANG_EN below.
*/

#include <Arduino.h>

// Sprache der Meldungen / language of the messages: Standard Deutsch. Fuer Englisch die naechste Zeile aktivieren
// (oder Build-Flag -DROLLO_LANG_EN) / default German. For English uncomment the next line (or use the build flag -DROLLO_LANG_EN)
// #define ROLLO_LANG_EN
#include "rollo_i18n.h"
#include <SPI.h>
#include <ELECHOUSE_CC1101_SRC_DRV.h>

// ---------- Einstellungen ----------
const float    RF_MHZ    = 433.92;
const float    RX_BW_KHZ = 203;      // Empfangsbandbreite (58 ... 812 kHz)
const uint16_t GAP_MIN_US = 2500;    // ab dieser Pulsdauer beginnt eine Aufnahme
const uint16_t GLITCH_US  = 80;      // kuerzere Pulse = Rauschen (Aufnahme verwerfen)
const uint8_t  RAW_N      = 120;     // Anzahl aufgezeichneter Pulse (240 Byte RAM)

// ---------- ISR-Zustand ----------
volatile uint16_t durBuf[RAW_N];     // Bit 15 = Pegel waehrend des Pulses (1 = HIGH), Rest = Dauer in us
volatile uint8_t  recCount = 0;
volatile bool     recording = false;
volatile bool     done = false;
volatile uint32_t lastEdge = 0;
volatile uint32_t edgeCount = 0;

static inline uint16_t pack(uint32_t d, bool high) {
  if (d > 0x7FFF) d = 0x7FFF;
  return (uint16_t)d | (high ? 0x8000 : 0);
}

ISR(INT0_vect) {
  uint32_t now = micros();
  uint32_t d = now - lastEdge;
  lastEdge = now;
  bool levelNow = PIND & _BV(PD2);        // Pegel NACH der Flanke
  edgeCount++;

  if (done) return;                       // Aufnahme liegt zur Ausgabe bereit

  if (!recording) {
    if (d >= GAP_MIN_US) {                // langer Puls -> Aufnahme starten (inkl. dieses Pulses)
      recording = true;
      recCount = 0;
      durBuf[recCount++] = pack(d, !levelNow);
    }
    return;
  }

  if (d < GLITCH_US) { recording = false; return; }   // Rauschen -> verwerfen

  durBuf[recCount++] = pack(d, !levelNow);
  if (recCount >= RAW_N) { recording = false; done = true; }
}

// ---------- Auswertung ----------
uint16_t snap[RAW_N];

void sortAsc(uint16_t* a, uint8_t n) {
  for (uint8_t i = 1; i < n; i++) {
    uint16_t v = a[i];
    int8_t j = i - 1;
    while (j >= 0 && a[j] > v) { a[j + 1] = a[j]; j--; }
    a[j + 1] = v;
  }
}

// Gruppiert sortierte Werte: neue Gruppe, wenn Wert > 1,25 x Gruppenstart
void printClusters(uint16_t* a, uint8_t n) {
  if (n == 0) { Serial.println(F(T_SN_NONE)); return; }
  uint8_t i = 0;
  while (i < n) {
    uint8_t j = i;
    uint32_t sum = 0;
    while (j < n && (uint32_t)a[j] * 4 <= (uint32_t)a[i] * 5) { sum += a[j]; j++; }
    uint8_t cnt = j - i;
    Serial.print(F("  ~")); Serial.print((uint16_t)(sum / cnt));
    Serial.print(F(" us  x")); Serial.println(cnt);
    i = j;
  }
}

void report() {
  uint16_t hi[RAW_N], lo[RAW_N];
  uint8_t nh = 0, nl = 0;

  noInterrupts();
  for (uint8_t i = 0; i < RAW_N; i++) snap[i] = durBuf[i];
  interrupts();

  Serial.println();
  Serial.println(F(T_SN_RECORDED));
  for (uint8_t i = 0; i < RAW_N; i++) {
    Serial.print((snap[i] & 0x8000) ? 'H' : 'L');
    Serial.print(snap[i] & 0x7FFF);
    Serial.print(' ');
    if (i % 12 == 11) Serial.println();
  }
  Serial.println();

  for (uint8_t i = 0; i < RAW_N; i++) {
    uint16_t d = snap[i] & 0x7FFF;
    if (snap[i] & 0x8000) hi[nh++] = d; else lo[nl++] = d;
  }
  sortAsc(hi, nh);
  sortAsc(lo, nl);
  Serial.println(F(T_SN_CLUSTERS_HIGH)); printClusters(hi, nh);
  Serial.println(F(T_SN_CLUSTERS_LOW));  printClusters(lo, nl);
  Serial.println(F(T_SN_REFERENCE));
}

// ---------- CC1101: RSSI-Monitor und Frequenzscan ----------
void printBar(int dbm) {
  int bars = (dbm + 100) / 4;                 // -100 dBm = 0 Balken
  if (bars < 0) bars = 0;
  if (bars > 20) bars = 20;
  for (int i = 0; i < bars; i++) Serial.print('#');
}

void rssiMonitor() {
  Serial.println(F(T_RSSI_START));
  int peak = -200;
  uint32_t t0 = millis(), tPrint = t0;
  while (millis() - t0 < 10000UL) {
    int r = ELECHOUSE_cc1101.getRssi();
    if (r > peak) peak = r;
    if (millis() - tPrint >= 250) {
      tPrint = millis();
      Serial.print(F(T_RSSI_MAX)); Serial.print(peak); Serial.print(F(" dBm  "));
      printBar(peak);
      Serial.println();
      peak = -200;
    }
  }
  Serial.println(F(T_RSSI_DONE));
}

void freqScan() {
  const float F0 = 433.30, STEP = 0.10;
  const uint8_t N = 13;                       // 433,3 ... 434,5 MHz
  const uint8_t PASSES = 5;
  int peak[N];
  for (uint8_t k = 0; k < N; k++) peak[k] = -200;

  Serial.println(F(T_SN_SCAN_START));
  for (uint8_t p = 0; p < PASSES; p++) {
    for (uint8_t k = 0; k < N; k++) {
      ELECHOUSE_cc1101.SetRx(F0 + STEP * k);
      delay(3);
      uint32_t t0 = millis();
      while (millis() - t0 < 60) {
        int r = ELECHOUSE_cc1101.getRssi();
        if (r > peak[k]) peak[k] = r;
      }
    }
  }
  ELECHOUSE_cc1101.SetRx(RF_MHZ);

  uint8_t best = 0;
  for (uint8_t k = 0; k < N; k++) {
    Serial.print(F("  ")); Serial.print(F0 + STEP * k, 2); Serial.print(F(" MHz  "));
    Serial.print(peak[k]); Serial.print(F(" dBm  "));
    printBar(peak[k]);
    Serial.println();
    if (peak[k] > peak[best]) best = k;
  }
  Serial.print(F(T_SN_STRONGEST)); Serial.print(F0 + STEP * best, 2);
  Serial.print(F(" MHz (")); Serial.print(peak[best]); Serial.println(F(" dBm)."));
  Serial.println(F(T_SN_SCAN_HINT1));
  Serial.println(F(T_SN_SCAN_HINT2));
}

// ---------- Seriell ----------
uint32_t statEdgesLast = 0, statMsLast = 0;
uint16_t captures = 0;

void printStatus() {
  noInterrupts();
  uint32_t e = edgeCount;
  interrupts();
  uint32_t now = millis();
  uint32_t dt = now - statMsLast;
  uint32_t perSec = dt ? ((e - statEdgesLast) * 1000UL) / dt : 0;
  statEdgesLast = e;
  statMsLast = now;
  Serial.print(F(T_SN_EDGES)); Serial.print(perSec);
  Serial.print(F(T_SN_CAPTURES)); Serial.println(captures);
}

void setup() {
  Serial.begin(115200);
  pinMode(2, INPUT);

  ELECHOUSE_cc1101.Init();                      // Asynchroner Seriell-Modus (Standard der Bibliothek)
  if (ELECHOUSE_cc1101.getCC1101()) Serial.println(F(T_CC1101_FOUND));
  else Serial.println(F(T_CC1101_MISSING));
  ELECHOUSE_cc1101.setModulation(2);            // 2 = ASK/OOK
  ELECHOUSE_cc1101.setMHZ(RF_MHZ);
  ELECHOUSE_cc1101.setRxBW(RX_BW_KHZ);
  ELECHOUSE_cc1101.SetRx();

  lastEdge = micros();
  statMsLast = millis();

  EICRA = (EICRA & ~(_BV(ISC01) | _BV(ISC00))) | _BV(ISC00);   // INT0: jede Flanke
  EIFR  = _BV(INTF0);
  EIMSK |= _BV(INT0);

  Serial.println(F(T_READY_SNIFFER));
  Serial.println(F(T_READY_SNIFFER_HINT));
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 's' || c == 'S') printStatus();
    else if (c == 'm' || c == 'M') rssiMonitor();
    else if (c == 'f' || c == 'F') freqScan();
    else if (c == 'h' || c == 'H') Serial.println(F(T_SN_HELP));
  }

  if (done) {
    captures++;
    report();
    noInterrupts();
    done = false;                       // erneut scharf schalten
    interrupts();
  }
}
