// Host-Test (PC) fuer die angepasste RC-Switch-Bibliothek und die Sendelogik der Sketches.
//
//  1. Eine simulierte Original-Fernbedienung (gemessene Zeiten, Jitter, schwankende Pause) wird mit
//     handleInterrupt() der Bibliothek dekodiert.
//  2. Die Sendelogik der Sketches (RC-Switch send() in drei Teilen) erzeugt Pulse, die mit derselben
//     Bibliothek wieder dekodiert werden: Rundlauf-Test.
//
// Die Funktion sendRollo() ist eine Kopie der Sendelogik aus rollo_nano_cc1101_kombi.ino.
// Bauen und starten:  make   (im Ordner firmware/tests/host)

#include <stdio.h>
#include <vector>
#include <random>
#include "Arduino.h"
#define private public
#include "../../libraries/RCSwitch/RCSwitch.h"
#undef private
#include "../../libraries/RCSwitch/RCSwitch.cpp"

static unsigned long now_us = 1000000;
static int lastLevel = 0;
struct Edge { unsigned long t; int level; };
static std::vector<Edge> edges;

void pinMode(int, int) {}
void digitalWrite(int, int v) { if (v != lastLevel) { lastLevel = v; edges.push_back({now_us, v}); } }
void delayMicroseconds(unsigned int us) { now_us += us; }
void delay(unsigned long ms) { now_us += ms * 1000UL; }
unsigned long micros() { return now_us; }
void attachInterrupt(int, void (*)(), int) {}
void detachInterrupt(int) {}

typedef RCSwitch::Protocol P;
typedef RCSwitch::HighLow HL;

// ---- Sendelogik wie im Sketch ----
const HL HL_INIT = {208, 66}, HL_ZERO = {13, 31}, HL_ONE = {28, 16};
void sendRollo(RCSwitch& tx, uint32_t id, uint8_t ch, uint8_t cmd, uint8_t repeats) {
    uint32_t a = (id << 4) | (ch & 0x0F);
    P pInit = {25, HL_INIT, HL_ZERO, HL_ONE, false};
    P pA = pInit; pA.syncFactor = (cmd & 0x80) ? HL_ONE : HL_ZERO;
    P pB = pInit; pB.syncFactor = (cmd & 0x01) ? HL_ONE : HL_ZERO;
    for (uint8_t r = 0; r < repeats; r++) {
        tx.setProtocol(pInit); tx.send(0, 0);
        tx.setProtocol(pA);    tx.send(a, 32);
        tx.setProtocol(pB);    tx.send((cmd >> 1) & 0x3F, 6);
        delay(10); delayMicroseconds(500);
    }
}

static std::mt19937 rng(7);

static int decodeStream(uint64_t& val, unsigned& bits, unsigned& proto) {
    int decodes = 0;
    for (auto& e : edges) {
        now_us = e.t;
        RCSwitch::handleInterrupt();
        if (RCSwitch::nReceivedValue) {
            val = RCSwitch::nReceivedValue; bits = RCSwitch::nReceivedBitlength; proto = RCSwitch::nReceivedProtocol;
            RCSwitch::nReceivedValue = 0; decodes++;
        }
    }
    return decodes;
}

int main() {
    int fail = 0, total = 0;

    // 1) Simulierte ORIGINAL-Fernbedienung nach den gemessenen Werten
    struct T { uint64_t frame; int jitter; };
    T tests[] = { {0x1234567011ULL, 0}, {0x123456701EULL, 0}, {0x1234567011ULL, 25}, {0x123456701EULL, 40},
                  {0xFFFFFFFFFFULL, 20}, {0x0000000001ULL, 20} };
    for (auto& t : tests) {
        edges.clear(); lastLevel = 0; now_us = 1000000;
        std::uniform_int_distribution<int> jd(-t.jitter, t.jitter), gd(-300, 300);
        auto J = [&](int v) { return v + (t.jitter ? jd(rng) : 0); };
        now_us += 60000; edges.push_back({now_us, 1}); lastLevel = 1;      // Beginn Frame 1 (steigende Flanke)
        unsigned long tt = now_us;
        for (int r = 0; r < 6; r++) {
            tt += J(5200); edges.push_back({tt, 0});                        // Init HIGH
            tt += J(1650); edges.push_back({tt, 1});                        // Init LOW
            for (int i = 39; i >= 0; i--) {
                bool b = (t.frame >> i) & 1;
                tt += J(b ? 690 : 330); edges.push_back({tt, 0});
                int low = (i == 0) ? 11000 + gd(rng) : (b ? 400 : 765);      // nach dem letzten Bit: Pause ca. 11 ms
                tt += (i == 0) ? low : J(low); edges.push_back({tt, 1});
            }
        }
        uint64_t v = 0; unsigned bits = 0, proto = 0;
        RCSwitch::nReceivedValue = 0;
        int n = decodeStream(v, bits, proto);
        bool ok = n >= 1 && v == t.frame && bits == 40 && proto == 13;
        printf("%s Fernbedienung %010llX, Jitter +-%d us: %d Dekodierungen\n", ok ? "OK    " : "FEHLER", (unsigned long long)t.frame, t.jitter, n);
        total++; fail += ok ? 0 : 1;
    }

    // 2) Eigener Sender (RC-Switch send) -> eigener Empfang
    uint32_t ids[] = {0x1234567, 0x0ABCDEF, 0xFFFFFFF, 0x0000001};
    uint8_t cmds[] = {0x11, 0x1E, 0x55, 0x33, 0x3C, 0xCC, 0x80, 0xFF, 0x01, 0x00};
    uint8_t chans[] = {0, 1, 2, 15};
    int roundtrip_fail = 0, roundtrip_total = 0;
    for (uint32_t id : ids) for (uint8_t cmd : cmds) for (uint8_t ch : chans) {
        edges.clear(); lastLevel = 0; now_us = 1000000;
        RCSwitch tx; tx.enableTransmit(4); tx.setRepeatTransmit(1);
        RCSwitch::nReceiveTolerance = 60;
        digitalWrite(4, 0);
        sendRollo(tx, id, ch, cmd, 6);
        uint64_t expect = ((uint64_t)id << 12) | ((uint64_t)ch << 8) | cmd;
        uint64_t v = 0; unsigned bits = 0, proto = 0;
        RCSwitch::nReceivedValue = 0;
        int n = decodeStream(v, bits, proto);
        bool ok = n >= 1 && v == expect && bits == 40 && proto == 13;
        roundtrip_total++;
        if (!ok) { roundtrip_fail++; printf("FEHLER Rundlauf id=%07X ch=%u cmd=%02X: %d Dekodierungen, Wert %010llX statt %010llX\n", id, ch, cmd, n, (unsigned long long)v, (unsigned long long)expect); }
    }
    printf("%s Rundlauf Sender -> Empfaenger: %d Kombinationen (ID, Kanal, Befehl), %d Fehler\n", roundtrip_fail ? "FEHLER" : "OK    ", roundtrip_total, roundtrip_fail);
    total++; fail += roundtrip_fail ? 1 : 0;

    // 3) Pulsbild des Senders (zum Vergleich mit den Messwerten der Fernbedienung)
    edges.clear(); lastLevel = 0; now_us = 1000000;
    RCSwitch tx; tx.enableTransmit(4); tx.setRepeatTransmit(1); digitalWrite(4, 0);
    sendRollo(tx, 0x1234567, 0, 0x11, 2);
    bool shape = edges.size() > 90;
    auto dur = [&](size_t i) { return edges[i].t - edges[i - 1].t; };
    shape = shape && dur(1) == 5200 && dur(2) == 1650                                   // Init
            && dur(3) == 325 && dur(4) == 775                                           // 1. Bit = 0 (ID 0x1234567 beginnt mit 0001 ...)
            && dur(9) == 700 && dur(10) == 400;                                         // 4. Bit = 1
    printf("%s Pulsformen des Senders: Init %lu/%lu us, Bit 0 %lu/%lu us, Bit 1 %lu/%lu us\n", shape ? "OK    " : "FEHLER",
           dur(1), dur(2), dur(3), dur(4), dur(9), dur(10));
    total++; fail += shape ? 0 : 1;

    printf("%d von %d Pruefungen bestanden\n", total - fail, total);
    return fail ? 1 : 0;
}
