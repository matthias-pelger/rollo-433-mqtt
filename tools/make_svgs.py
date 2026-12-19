#!/usr/bin/env python3
"""Zeichnungen (SVG) fuer docs/images / Drawings (SVG) for docs/images.

Alle sichtbaren Texte kommen aus dem Uebersetzungskatalog (Schluessel "svg.*" in i18n/<sprache>.json).
All visible texts come from the translation catalog (keys "svg.*" in i18n/<language>.json).

Aufruf / usage:  python3 tools/i18n.py build      (erzeugt alle Sprachen / builds all languages)
Dateinamen / file names:  docs/images/<name>.<sprache>.svg
"""
import html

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


def esc(s):
    return html.escape(str(s), quote=False)


def svg_open(w, h, title, desc):
    marks = ""
    for mid, color in (("ac", CORAL), ("ab", BLUE), ("ag", GRAY)):
        marks += (f'<marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
                  f'<path d="M2 1L8 5L2 9" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker>\n')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">\n'
            f'<title id="t">{esc(title)}</title>\n<desc id="d">{esc(desc)}</desc>\n<defs>\n{marks}</defs>\n'
            f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>\n')


def title(w, text, sub=None):
    s = f'<text x="{w/2}" y="26" text-anchor="middle" {FONT} font-size="18" font-weight="bold" fill="{INK}">{esc(text)}</text>\n'
    if sub:
        s += f'<text x="{w/2}" y="46" text-anchor="middle" {FONT} font-size="12" fill="#5F5E5A">{esc(sub)}</text>\n'
    return s


def box(x, y, w, h, theme, head, sub=None, rows=(), head_y=22):
    t = THEMES[theme]
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{t["fill"]}" stroke="{t["stroke"]}" stroke-width="1"/>\n'
    s += f'<text x="{x + w/2}" y="{y + head_y}" text-anchor="middle" dominant-baseline="central" {FONT} font-size="15" font-weight="bold" fill="{t["title"]}">{esc(head)}</text>\n'
    if sub:
        s += f'<text x="{x + w/2}" y="{y + head_y + 18}" text-anchor="middle" dominant-baseline="central" {FONT} font-size="12" fill="{t["text"]}">{esc(sub)}</text>\n'
    for (tx, ty, label, anchor) in rows:
        s += f'<text x="{tx}" y="{ty}" text-anchor="{anchor}" dominant-baseline="central" {FONT} font-size="14" fill="{t["title"]}">{esc(label)}</text>\n'
    return s


def text(x, y, label, anchor="middle", size=12, color="#5F5E5A", weight="normal"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" dominant-baseline="central" {FONT} font-size="{size}" font-weight="{weight}" fill="{color}">{esc(label)}</text>\n'


def line(x1, y1, x2, y2, color, width=1.5, marker=None, both=False):
    m = f' marker-end="url(#{marker})"' if marker else ""
    if both and marker:
        m += f' marker-start="url(#{marker})"'
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" fill="none"{m}/>\n'


def path(d, color, width=1.5):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>\n'


def dot(x, y, color, r=3.5):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>\n'


def resistor(x, y, w, label):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="4" fill="#FFFFFF" stroke="{GRAY}" stroke-width="1"/>\n'
            + text(x + w / 2, y + 11, label, size=14, color=INK))


def legend(y, items, x0=40):
    s, x = "", x0
    for kind, color, label, width in items:
        if kind == "line":
            s += line(x, y, x + 24, y, color, 2.5) + text(x + 30, y, label, "start")
            x += 30 + width
        else:
            s += text(x, y, label, "start")
            x += width
    return s


def wiring_level_shifter(T):
    W, H, dy = 680, 500, 34
    s = svg_open(W, H, T("svg.ls.pic_title"), T("svg.ls.desc"))
    s += title(W, T("svg.ls.title"), T("svg.ls.subtitle"))
    s += f'<g transform="translate(0,{dy})">\n'
    rows_nano = [(168, 122, "3V3", "end"), (168, 146, "5V", "end"), (168, 184, "D13 · SCK", "end"), (168, 208, "D11 · MOSI", "end"),
                 (168, 232, "D10 · CSN", "end"), (168, 256, "D4 · GDO0", "end"), (168, 280, "D12 · MISO", "end"), (168, 304, "D2 · GDO2", "end"),
                 (105, 336, "GND", "middle")]
    s += box(30, 50, 150, 302, "coral", "Arduino Nano", T("svg.logic5"), rows_nano)
    rows_ls = [(403, 122, T("svg.ls.vcca"), "end"), (277, 146, "VCCB (5 V)", "start"),
               (403, 146, "OE", "end"), (340, 336, "GND", "middle")]
    for i, y in enumerate((184, 208, 232, 256, 280, 304), 1):
        rows_ls += [(277, y, f"B{i}", "start"), (403, y, f"A{i}", "end")]
    s += box(265, 50, 150, 302, "gray", T("svg.ls.name"), T("svg.ls.sub"), rows_ls)
    rows_cc = [(512, 122, "VCC", "start"), (512, 184, "SCK", "start"), (512, 208, "SI (MOSI)", "start"), (512, 232, "CSN", "start"),
               (512, 256, "GDO0", "start"), (512, 280, "SO (MISO)", "start"), (512, 304, "GDO2", "start"), (575, 336, "GND", "middle")]
    s += box(500, 50, 150, 302, "blue", T("svg.cc1101"), T("svg.logic33"), rows_cc)
    for x1, x2 in ((42, 168), (277, 403), (512, 638)):
        s += line(x1, 166, x2, 166, "#D3D1C7", 0.8)
    for y in (184, 208, 232, 256):
        s += line(180, y, 263, y, CORAL, 1.5, "ac") + line(417, y, 498, y, BLUE, 1.5, "ab")
    for y in (280, 304):
        s += line(498, y, 419, y, BLUE, 1.5, "ab") + line(263, y, 182, y, CORAL, 1.5, "ac")
    s += line(180, 146, 265, 146, CORAL, 2.5)
    s += path("M180 122 H222 V34 H457 V146", BLUE, 2.5)
    s += line(415, 122, 500, 122, BLUE, 2.5) + line(415, 146, 457, 146, BLUE, 2.5) + dot(457, 122, BLUE)
    s += path("M105 352 V372 H575 V352", GRAY, 2.5) + line(340, 352, 340, 372, GRAY, 2.5) + dot(340, 372, GRAY)
    s += legend(410, [("line", CORAL, T("svg.legend.side5"), 100), ("line", BLUE, T("svg.legend.side33"), 110),
                      ("line", GRAY, T("svg.legend.gnd"), 150), ("text", None, T("svg.legend.arrow"), 160)])
    s += text(40, 436, T("svg.ls.note"), "start", 11)
    return s + "</g>\n</svg>\n"


def wiring_dividers(T):
    W, H, dy = 680, 660, 34
    s = svg_open(W, H, T("svg.dv.pic_title"), T("svg.dv.desc"))
    s += title(W, T("svg.dv.title"), T("svg.dv.subtitle"))
    s += f'<g transform="translate(0,{dy})">\n'
    rows_nano = [(168, 122, "3V3", "end"), (168, 166, "D13 · SCK", "end"), (168, 230, "D11 · MOSI", "end"), (168, 294, "D10 · CSN", "end"),
                 (168, 358, "D4 · GDO0", "end"), (168, 422, "D12 · MISO", "end"), (168, 458, "D2 · GDO2", "end"), (105, 496, "GND", "middle")]
    s += box(30, 50, 150, 462, "coral", "Arduino Nano", T("svg.logic5"), rows_nano)
    rows_cc = [(512, 122, "VCC", "start"), (512, 166, "SCK", "start"), (512, 230, "SI (MOSI)", "start"), (512, 294, "CSN", "start"),
               (512, 358, "GDO0", "start"), (512, 422, "SO (MISO)", "start"), (512, 458, "GDO2", "start"), (575, 496, "GND", "middle")]
    s += box(500, 50, 150, 462, "blue", T("svg.cc1101"), T("svg.logic33"), rows_cc)
    s += line(180, 122, 500, 122, BLUE, 2.5)
    for y in (166, 230, 294, 358):
        s += line(180, y, 222, y, CORAL, 1.5) + resistor(222, y - 11, 64, "1 kΩ")
        s += line(286, y, 498, y, BLUE, 1.5, "ab") + dot(360, y, BLUE, 3)
        s += line(360, y, 360, y + 12, BLUE, 1.5) + resistor(334, y + 12, 52, "2 kΩ")
        s += line(360, y + 34, 360, y + 42, GRAY, 1.5)
        s += line(348, y + 42, 372, y + 42, GRAY, 1.5) + line(353, y + 46, 367, y + 46, GRAY, 1.5) + line(357, y + 50, 363, y + 50, GRAY, 1.5)
    for y in (422, 458):
        s += line(498, y, 182, y, BLUE, 1.5, "ab") + text(430, y + 15, T("svg.dv.direct"), size=12)
    s += path("M105 512 V532 H575 V512", GRAY, 2.5)
    s += legend(566, [("line", CORAL, T("svg.legend.side5"), 100), ("line", BLUE, T("svg.legend.side33"), 110), ("line", GRAY, T("svg.dv.legend_gnd"), 250)])
    s += text(40, 592, T("svg.dv.note1"), "start", 12) + text(40, 612, T("svg.dv.note2"), "start", 12)
    return s + "</g>\n</svg>\n"


def architecture(T):
    W, H = 1000, 400
    s = svg_open(W, H, T("svg.ar.pic_title"), T("svg.ar.desc"))
    s += title(W, T("svg.ar.title"), T("svg.ar.subtitle"))
    s += box(20, 80, 170, 80, "gray", T("svg.ar.remote"), T("svg.ar.remote_sub"), head_y=28)
    s += box(260, 80, 190, 80, "coral", "Arduino Nano + CC1101", T("svg.ar.nano_sub"), head_y=28)
    s += box(520, 80, 190, 80, "green", "Raspberry Pi", "rollo_mqtt_gateway.py", head_y=28)
    s += box(780, 80, 200, 80, "purple", T("svg.ar.broker"), T("svg.ar.broker_sub"), head_y=28)
    s += box(260, 260, 190, 80, "gray", T("svg.ar.motors"), T("svg.ar.motors_sub"), head_y=28)
    s += box(620, 260, 170, 80, "amber", "ioBroker", T("svg.ar.iob_sub"), head_y=28)
    s += box(820, 260, 160, 80, "teal", "Home Assistant", T("svg.ar.ha_sub"), head_y=28)
    s += line(190, 120, 258, 120, GRAY, 2, "ag") + text(224, 104, T("svg.ar.freq"), size=11) + text(224, 138, T("svg.ar.received"), size=11)
    s += line(450, 112, 518, 112, GRAY, 2, "ag") + line(518, 130, 450, 130, GRAY, 2, "ag") + text(484, 96, T("svg.ar.usb"), size=11)
    s += line(710, 112, 778, 112, GRAY, 2, "ag") + line(778, 130, 710, 130, GRAY, 2, "ag") + text(744, 96, "MQTT", size=11)
    s += line(355, 160, 355, 258, GRAY, 2, "ag") + text(363, 209, T("svg.ar.send"), "start", 11)
    s += line(850, 160, 740, 258, GRAY, 2, "ag", both=True) + line(930, 160, 900, 258, GRAY, 2, "ag", both=True)
    s += text(690, 215, "MQTT", size=11) + text(935, 215, "MQTT", "start", 11)
    s += text(500, 380, T("svg.ar.footer"), size=12)
    return s + "</svg>\n"


def protocol(T):
    W, H = 900, 470
    s = svg_open(W, H, T("svg.pr.pic_title"), T("svg.pr.desc"))
    s += title(W, T("svg.pr.title"), T("svg.pr.subtitle"))
    HI, LO = 100, 150
    high = lambda us: T("svg.pr.high", us=us)
    low = lambda us: T("svg.pr.low", us=us)
    ox = 40
    s += path(f"M{ox} {LO} H{ox+20} V{HI} H{ox+80}", INK, 2.5)
    s += path(f"M{ox+86} {HI+6} L{ox+92} {HI-6}", INK, 1.5) + path(f"M{ox+94} {HI+6} L{ox+100} {HI-6}", INK, 1.5)
    s += path(f"M{ox+106} {HI} H{ox+135} V{LO} H{ox+270}", INK, 2.5)
    s += text(ox + 80, 78, high(5200), size=12, color=INK) + text(ox + 205, 172, low(1650), size=12, color=INK)
    s += text(ox + 135, 200, T("svg.pr.init"), size=13, color=INK, weight="bold")
    ox = 340
    s += path(f"M{ox} {LO} H{ox+15} V{HI} H{ox+15+55} V{LO} H{ox+15+55+128}", INK, 2.5)
    s += text(ox + 42, 78, high(330), size=12, color=INK) + text(ox + 134, 172, low(765), size=12, color=INK)
    s += text(ox + 90, 200, "Bit 0", size=13, color=INK, weight="bold")
    ox = 600
    s += path(f"M{ox} {LO} H{ox+15} V{HI} H{ox+15+115} V{LO} H{ox+15+115+67}", INK, 2.5)
    s += text(ox + 72, 78, high(690), size=12, color=INK) + text(ox + 148, 172, low(400), size=12, color=INK)
    s += text(ox + 105, 200, "Bit 1", size=13, color=INK, weight="bold")
    s += line(30, 222, 870, 222, "#D3D1C7", 0.8)
    s += text(W / 2, 244, T("svg.pr.frame_title"), size=14, color=INK, weight="bold")
    x0, y0, h = 25, 268, 54
    unit = 460 / 28
    parts = [("Init", 90, "gray", T("svg.pr.init_time")), (T("svg.pr.id"), 460, "blue", "Bit 39 … 12"), (T("svg.pr.channel"), unit * 4, "amber", "Bit 11 … 8"),
             (T("svg.pr.command"), unit * 8, "coral", "Bit 7 … 0"), (T("svg.pr.pause"), 100, "gray", T("svg.pr.pause_sub"))]
    x = x0
    for name, w, theme, sub in parts:
        t = THEMES[theme]
        s += f'<rect x="{x:.1f}" y="{y0}" width="{w:.1f}" height="{h}" fill="{t["fill"]}" stroke="{t["stroke"]}" stroke-width="1"/>\n'
        s += text(x + w / 2, y0 + 20, name, size=13, color=t["title"], weight="bold") + text(x + w / 2, y0 + 39, sub, size=11, color=t["text"])
        x += w
    s += text(x0 + 90 + 230, 340, T("svg.pr.id_note"), size=12)
    s += text(x0 + 90 + 460 + unit * 2, 340, T("svg.pr.channel_all"), size=12) + text(x0 + 90 + 460 + unit * 2, 356, T("svg.pr.channel_single"), size=12)
    s += line(30, 392, 870, 392, "#D3D1C7", 0.8)
    s += text(W / 2, 414, T("svg.pr.commands"), size=14, color=INK, weight="bold")
    s += text(W / 2, 438, T("svg.pr.note1"), size=12) + text(W / 2, 456, T("svg.pr.note2"), size=12)
    return s + "</svg>\n"


# Dateiname (ohne Sprache und .svg) -> Funktion
DRAWINGS = {
    "wiring-level-shifter": wiring_level_shifter,
    "wiring-voltage-dividers": wiring_dividers,
    "architecture": architecture,
    "protocol": protocol,
}


def render_all(T):
    """Gibt {Dateiname-ohne-Sprache: SVG-Text} fuer eine Sprache zurueck (T = Uebersetzungsfunktion)."""
    return {name: fn(T) for name, fn in DRAWINGS.items()}
