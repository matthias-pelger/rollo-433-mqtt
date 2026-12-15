#!/usr/bin/env python3
"""Erzeugt die Zeichnungen (SVG) in diesem Ordner:  python3 make_svgs.py  (feste Farben, weisser Hintergrund)."""
import pathlib

OUT = pathlib.Path(__file__).resolve().parent
FONT = 'font-family="Helvetica, Arial, sans-serif"'

THEMES = {
    "coral":  dict(fill="#FAECE7", stroke="#D85A30", title="#712B13", text="#993C1D"),
    "blue":   dict(fill="#E6F1FB", stroke="#378ADD", title="#0C447C", text="#185FA5"),
    "gray":   dict(fill="#F1EFE8", stroke="#888780", title="#2C2C2A", text="#5F5E5A"),
    "green":  dict(fill="#EAF3DE", stroke="#639922", title="#27500A", text="#3B6D11"),
    "purple": dict(fill="#EEEDFE", stroke="#7F77DD", title="#3C3489", text="#534AB7"),
    "amber":  dict(fill="#FAEEDA", stroke="#BA7517", title="#633806", text="#854F0B"),
    "teal":   dict(fill="#E1F5EE", stroke="#1D9E75", title="#085041", text="#0F6E56"),
}
CORAL, BLUE, GRAY, INK = "#D85A30", "#378ADD", "#888780", "#2C2C2A"


def svg_open(w, h, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">\n'
            f'<title id="t">{title}</title>\n<desc id="d">{desc}</desc>\n'
            f'<defs>\n'
            f'<marker id="ac" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="{CORAL}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker>\n'
            f'<marker id="ab" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="{BLUE}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker>\n'
            f'<marker id="ag" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="{GRAY}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker>\n'
            f'</defs>\n<rect width="{w}" height="{h}" fill="#FFFFFF"/>\n')


def title(w, text, sub=None):
    s = f'<text x="{w/2}" y="26" text-anchor="middle" {FONT} font-size="18" font-weight="bold" fill="{INK}">{text}</text>\n'
    if sub:
        s += f'<text x="{w/2}" y="46" text-anchor="middle" {FONT} font-size="12" fill="#5F5E5A">{sub}</text>\n'
    return s


def box(x, y, w, h, theme, head, sub=None, rows=(), anchor_rows="start", row_x=12, head_y=22):
    t = THEMES[theme]
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{t["fill"]}" stroke="{t["stroke"]}" stroke-width="1"/>\n'
    s += f'<text x="{x + w/2}" y="{y + head_y}" text-anchor="middle" dominant-baseline="central" {FONT} font-size="15" font-weight="bold" fill="{t["title"]}">{head}</text>\n'
    if sub:
        s += f'<text x="{x + w/2}" y="{y + head_y + 18}" text-anchor="middle" dominant-baseline="central" {FONT} font-size="12" fill="{t["text"]}">{sub}</text>\n'
    for (tx, ty, label, anchor) in rows:
        s += f'<text x="{tx}" y="{ty}" text-anchor="{anchor}" dominant-baseline="central" {FONT} font-size="14" fill="{t["title"]}">{label}</text>\n'
    return s


def text(x, y, label, anchor="middle", size=12, color="#5F5E5A", weight="normal"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" dominant-baseline="central" {FONT} font-size="{size}" font-weight="{weight}" fill="{color}">{label}</text>\n'


def line(x1, y1, x2, y2, color, width=1.5, marker=None, dash=None, both=False):
    m = f' marker-end="url(#{marker})"' if marker else ""
    if both and marker:
        m += f' marker-start="url(#{marker})"'
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" fill="none"{m}{d}/>\n'


def path(d, color, width=1.5, marker=None):
    m = f' marker-end="url(#{marker})"' if marker else ""
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{m}/>\n'


def dot(x, y, color, r=3.5):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>\n'


def resistor(x, y, w, label):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="4" fill="#FFFFFF" stroke="{GRAY}" stroke-width="1"/>\n'
            + text(x + w / 2, y + 11, label, size=14, color=INK))


def legend(y, items, x0=40):
    s, x = "", x0
    for kind, color, label, width in items:
        if kind == "line":
            s += line(x, y, x + 24, y, color, 2.5)
            s += text(x + 30, y, label, "start")
            x += 30 + width
        else:
            s += text(x, y, label, "start")
            x += width
    return s


# ----------------------------------------------------------------------------------------------------
def wiring_level_shifter():
    W, H, dy = 680, 500, 34
    s = svg_open(W, H, "Verdrahtung Arduino Nano, Pegelwandler und CC1101",
                 "Der Arduino Nano (5 V) ist ueber einen 8-Kanal-Pegelwandler (TXS0108E) mit dem CC1101-Modul (3,3 V) verbunden: "
                 "SCK, MOSI, CSN und GDO0 vom Nano zum Modul, MISO und GDO2 vom Modul zum Nano, dazu Versorgung und Masse.")
    s += title(W, "Verdrahtung mit Pegelwandler", "Arduino Nano ↔ 8-Kanal-Pegelwandler (TXS0108E o. ä.) ↔ CC1101")
    s += f'<g transform="translate(0,{dy})">\n'
    rows_nano = [(168, 122, "3V3", "end"), (168, 146, "5V", "end"), (168, 184, "D13 · SCK", "end"), (168, 208, "D11 · MOSI", "end"),
                 (168, 232, "D10 · CSN", "end"), (168, 256, "D4 · GDO0", "end"), (168, 280, "D12 · MISO", "end"), (168, 304, "D2 · GDO2", "end"),
                 (105, 336, "GND", "middle")]
    s += box(30, 50, 150, 302, "coral", "Arduino Nano", "5-V-Logik", rows_nano)
    rows_ls = [(403, 122, "VCCA (3,3 V)", "end"), (277, 146, "VCCB (5 V)", "start"), (403, 146, "OE", "end"), (340, 336, "GND", "middle")]
    for i, y in enumerate((184, 208, 232, 256, 280, 304), 1):
        rows_ls += [(277, y, f"B{i}", "start"), (403, y, f"A{i}", "end")]
    s += box(265, 50, 150, 302, "gray", "Pegelwandler", "8 Kanal, bidirektional", rows_ls)
    rows_cc = [(512, 122, "VCC", "start"), (512, 184, "SCK", "start"), (512, 208, "SI (MOSI)", "start"), (512, 232, "CSN", "start"),
               (512, 256, "GDO0", "start"), (512, 280, "SO (MISO)", "start"), (512, 304, "GDO2", "start"), (575, 336, "GND", "middle")]
    s += box(500, 50, 150, 302, "blue", "CC1101-Modul", "3,3-V-Logik", rows_cc)
    for x1, x2 in ((42, 168), (277, 403), (512, 638)):
        s += line(x1, 166, x2, 166, "#D3D1C7", 0.8)
    for y in (184, 208, 232, 256):                               # Nano -> CC1101
        s += line(180, y, 263, y, CORAL, 1.5, "ac")
        s += line(417, y, 498, y, BLUE, 1.5, "ab")
    for y in (280, 304):                                         # CC1101 -> Nano
        s += line(498, y, 419, y, BLUE, 1.5, "ab")
        s += line(263, y, 182, y, CORAL, 1.5, "ac")
    s += line(180, 146, 265, 146, CORAL, 2.5)                    # 5 V
    s += path("M180 122 H222 V34 H457 V146", BLUE, 2.5)          # 3,3 V
    s += line(415, 122, 500, 122, BLUE, 2.5) + line(415, 146, 457, 146, BLUE, 2.5) + dot(457, 122, BLUE)
    s += path("M105 352 V372 H575 V352", GRAY, 2.5) + line(340, 352, 340, 372, GRAY, 2.5) + dot(340, 372, GRAY)   # GND
    s += legend(410, [("line", CORAL, "5-V-Seite", 100), ("line", BLUE, "3,3-V-Seite", 110), ("line", GRAY, "GND (gemeinsam)", 150), ("text", None, "Pfeil = Signalrichtung", 160)])
    s += text(40, 436, "OE des Pegelwandlers an 3,3 V legen. Beschriftung am CC1101-Modul kann abweichen (SI = MOSI, SO/GDO1 = MISO).", "start", 11)
    s += "</g>\n</svg>\n"
    return s


def wiring_dividers():
    W, H, dy = 680, 660, 34
    s = svg_open(W, H, "Verdrahtung Arduino Nano und CC1101 mit Spannungsteilern",
                 "Vier Leitungen vom Nano zum CC1101 (SCK, MOSI, CSN, GDO0) laufen ueber je einen Spannungsteiler aus 1 Kiloohm in Reihe "
                 "und 2 Kiloohm gegen Masse. MISO und GDO2 gehen direkt vom CC1101 zum Nano.")
    s += title(W, "Verdrahtung mit Spannungsteilern", "Günstige Variante ohne Pegelwandler: 4 × 1 kΩ + 4 × 2 kΩ")
    s += f'<g transform="translate(0,{dy})">\n'
    rows_nano = [(168, 122, "3V3", "end"), (168, 166, "D13 · SCK", "end"), (168, 230, "D11 · MOSI", "end"), (168, 294, "D10 · CSN", "end"),
                 (168, 358, "D4 · GDO0", "end"), (168, 422, "D12 · MISO", "end"), (168, 458, "D2 · GDO2", "end"), (105, 496, "GND", "middle")]
    s += box(30, 50, 150, 462, "coral", "Arduino Nano", "5-V-Logik", rows_nano)
    rows_cc = [(512, 122, "VCC", "start"), (512, 166, "SCK", "start"), (512, 230, "SI (MOSI)", "start"), (512, 294, "CSN", "start"),
               (512, 358, "GDO0", "start"), (512, 422, "SO (MISO)", "start"), (512, 458, "GDO2", "start"), (575, 496, "GND", "middle")]
    s += box(500, 50, 150, 462, "blue", "CC1101-Modul", "3,3-V-Logik", rows_cc)
    s += line(180, 122, 500, 122, BLUE, 2.5)
    for y in (166, 230, 294, 358):
        s += line(180, y, 222, y, CORAL, 1.5)
        s += resistor(222, y - 11, 64, "1 kΩ")
        s += line(286, y, 498, y, BLUE, 1.5, "ab") + dot(360, y, BLUE, 3)
        s += line(360, y, 360, y + 12, BLUE, 1.5) + resistor(334, y + 12, 52, "2 kΩ")
        s += line(360, y + 34, 360, y + 42, GRAY, 1.5)
        s += line(348, y + 42, 372, y + 42, GRAY, 1.5) + line(353, y + 46, 367, y + 46, GRAY, 1.5) + line(357, y + 50, 363, y + 50, GRAY, 1.5)
    for y in (422, 458):
        s += line(498, y, 182, y, BLUE, 1.5, "ab")
        s += text(430, y + 15, "direkt", size=12)
    s += path("M105 512 V532 H575 V512", GRAY, 2.5)
    s += legend(566, [("line", CORAL, "5-V-Seite", 100), ("line", BLUE, "3,3-V-Seite", 110), ("line", GRAY, "GND, alle Massesymbole verbunden", 250)])
    s += text(40, 592, "Teiler: 5 V × 2 kΩ / (1 kΩ + 2 kΩ) = 3,3 V.  Pfeile zeigen die Signalrichtung.", "start", 12)
    s += text(40, 612, "Für GDO0 sind auch 4,7 kΩ / 10 kΩ möglich (langsames Signal, geringere Last).", "start", 12)
    s += "</g>\n</svg>\n"
    return s


def architecture():
    W, H = 1000, 400
    s = svg_open(W, H, "Systemübersicht", "Der Handsender und die Funkmotoren sprechen 433,92 MHz mit dem Arduino Nano mit CC1101. "
                 "Der Nano ist per USB mit dem Raspberry Pi verbunden, auf dem das MQTT-Gateway laeuft. Das Gateway spricht MQTT mit dem Broker, "
                 "an dem ioBroker und Home Assistant haengen.")
    s += title(W, "Systemübersicht", "Funk ↔ Nano ↔ Raspberry Pi ↔ MQTT ↔ Smart Home")
    s += box(20, 80, 170, 80, "gray", "Handsender", "vorhandene Fernbedienung", head_y=28)
    s += box(260, 80, 190, 80, "coral", "Arduino Nano + CC1101", "Funk-Bridge (RX und TX)", head_y=28)
    s += box(520, 80, 190, 80, "green", "Raspberry Pi", "rollo_mqtt_gateway.py", head_y=28)
    s += box(780, 80, 200, 80, "purple", "MQTT-Broker", "Mosquitto oder ioBroker-Adapter", head_y=28)
    s += box(260, 260, 190, 80, "gray", "Funk-Rohrmotoren", "Kanal 1 und 2 (0 = beide)", head_y=28)
    s += box(620, 260, 170, 80, "amber", "ioBroker", "Skript rollo_mqtt.js", head_y=28)
    s += box(820, 260, 160, 80, "teal", "Home Assistant", "MQTT-Discovery", head_y=28)
    # Pfeile
    s += line(190, 120, 258, 120, GRAY, 2, "ag") + text(224, 104, "433,92 MHz", size=11) + text(224, 138, "empfangen", size=11)
    s += line(450, 112, 518, 112, GRAY, 2, "ag") + line(518, 130, 450, 130, GRAY, 2, "ag") + text(484, 96, "USB seriell", size=11)
    s += line(710, 112, 778, 112, GRAY, 2, "ag") + line(778, 130, 710, 130, GRAY, 2, "ag") + text(744, 96, "MQTT", size=11)
    s += line(355, 160, 355, 258, GRAY, 2, "ag") + text(363, 209, "433,92 MHz senden", "start", 11)
    s += line(850, 160, 740, 258, GRAY, 2, "ag", both=True)
    s += line(930, 160, 900, 258, GRAY, 2, "ag", both=True)
    s += text(690, 215, "MQTT", size=11) + text(935, 215, "MQTT", "start", 11)
    s += text(500, 380, "Befehle laufen von rechts nach links (MQTT → Gateway → Nano → Motor), Meldungen des Handsenders und Positionen von links nach rechts.", size=12)
    s += "</svg>\n"
    return s


def protocol():
    W, H = 900, 470
    s = svg_open(W, H, "Funkprotokoll", "Aufbau eines Frames: Init-Impuls, 40 Bit (28 Bit ID, 4 Bit Kanal, 8 Bit Befehl) und eine Pause von etwa 11 Millisekunden. "
                 "Ein Bit 0 ist etwa 330 Mikrosekunden HIGH und 765 LOW, ein Bit 1 etwa 690 HIGH und 400 LOW.")
    s += title(W, "Funkprotokoll (433,92 MHz, OOK)", "Zeiten gemessen an einem Handsender; Pulsformen nicht maßstabsgetreu")
    HI, LO = 100, 150

    def wave(ox, segs, label_y):
        """segs: Liste (Pegel, Laenge_px); beginnt auf LOW. Gibt Pfad-String zurueck."""
        x, y = ox, LO
        d = f"M{x} {y}"
        for lvl, ln in segs:
            ny = HI if lvl == "H" else LO
            if ny != y:
                d += f" V{ny}"; y = ny
            x += ln
            d += f" H{x}"
        return d

    # Panel 1: Init
    ox = 40
    d = f"M{ox} {LO} H{ox+20} V{HI} H{ox+80}"
    s += path(d, INK, 2.5)
    s += path(f"M{ox+86} {HI+6} L{ox+92} {HI-6}", INK, 1.5) + path(f"M{ox+94} {HI+6} L{ox+100} {HI-6}", INK, 1.5)   # Unterbrechung
    s += path(f"M{ox+106} {HI} H{ox+135} V{LO} H{ox+270}", INK, 2.5)
    s += text(ox + 80, 78, "HIGH ≈ 5200 µs", size=12, color=INK) + text(ox + 205, 172, "LOW ≈ 1650 µs", size=12, color=INK)
    s += text(ox + 135, 200, "Init-Impuls", size=13, color=INK, weight="bold")
    # Panel 2: Bit 0
    ox = 340
    s += path(f"M{ox} {LO} H{ox+15} V{HI} H{ox+15+55} V{LO} H{ox+15+55+128}", INK, 2.5)
    s += text(ox + 42, 78, "HIGH ≈ 330 µs", size=12, color=INK) + text(ox + 134, 172, "LOW ≈ 765 µs", size=12, color=INK)
    s += text(ox + 90, 200, "Bit 0", size=13, color=INK, weight="bold")
    # Panel 3: Bit 1
    ox = 600
    s += path(f"M{ox} {LO} H{ox+15} V{HI} H{ox+15+115} V{LO} H{ox+15+115+67}", INK, 2.5)
    s += text(ox + 72, 78, "HIGH ≈ 690 µs", size=12, color=INK) + text(ox + 148, 172, "LOW ≈ 400 µs", size=12, color=INK)
    s += text(ox + 105, 200, "Bit 1", size=13, color=INK, weight="bold")
    s += line(30, 222, 870, 222, "#D3D1C7", 0.8)

    # Frame-Aufbau
    s += text(W / 2, 244, "Ein Frame (der Sender wiederholt ihn je Befehl 5-mal)", size=14, color=INK, weight="bold")
    x0, y0, h = 25, 268, 54
    unit = 460 / 28
    parts = [("Init", 90, "gray", "5,2 + 1,65 ms"), ("ID  (28 Bit)", 460, "blue", "Bit 39 … 12"), ("Kanal", unit * 4, "amber", "Bit 11 … 8"),
             ("Befehl  (8 Bit)", unit * 8, "coral", "Bit 7 … 0"), ("Pause", 100, "gray", "≈ 11 ms LOW")]
    x = x0
    for name, w, theme, sub in parts:
        t = THEMES[theme]
        s += f'<rect x="{x:.1f}" y="{y0}" width="{w:.1f}" height="{h}" fill="{t["fill"]}" stroke="{t["stroke"]}" stroke-width="1"/>\n'
        s += text(x + w / 2, y0 + 20, name, size=13, color=t["title"], weight="bold") + text(x + w / 2, y0 + 39, sub, size=11, color=t["text"])
        x += w
    s += text(x0 + 90 + 230, 340, "28 Bit: Kennung des Handsenders (fest, je Gerät verschieden)", size=12)
    s += text(x0 + 90 + 460 + unit * 2, 340, "0 = alle", size=12) + text(x0 + 90 + 460 + unit * 2, 356, "1, 2 = einzeln", size=12)
    s += line(30, 392, 870, 392, "#D3D1C7", 0.8)
    s += text(W / 2, 414, "Befehle:  0x11 = hoch   ·   0x55 = stop   ·   0x33 = runter", size=14, color=INK, weight="bold")
    s += text(W / 2, 438, "Zusätzlich sendet der Handsender nach hoch/runter 0x1E bzw. 0x3C (Vermutung: bei längerem Tastendruck).", size=12)
    s += text(W / 2, 456, "Der Empfang prüft Init-Impuls und Bitlängen; ein Bit ist 1, wenn der HIGH-Teil länger als 500 µs ist.", size=12)
    s += "</svg>\n"
    return s


OUT.mkdir(parents=True, exist_ok=True)
for name, fn in (("verdrahtung-pegelwandler.svg", wiring_level_shifter), ("verdrahtung-spannungsteiler.svg", wiring_dividers),
                 ("architektur.svg", architecture), ("protokoll.svg", protocol)):
    (OUT / name).write_text(fn(), encoding="utf-8")
    print("geschrieben:", name)
