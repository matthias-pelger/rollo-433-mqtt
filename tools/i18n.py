#!/usr/bin/env python3
"""Übersetzungswerkzeug / Translation tool

Der Übersetzungskatalog liegt in i18n/<sprache>.json (flache Schlüssel -> Text). Dieses Werkzeug
The translation catalog lives in i18n/<language>.json (flat key -> text). This tool

  build          erzeugt alle abgeleiteten Dateien / generates all derived files:
                 firmware/*/rollo_i18n.h, Textblöcke im Gateway und im ioBroker-Skript,
                 Zeichnungen docs/images/*.<sprache>.svg, Sprachumschalter in den Dokumenten
  check          prüft Katalog, Dokumente und erzeugte Dateien (Exit-Code 1 bei Fehlern)
  status         zeigt, wie vollständig jede Sprache ist
  new-language   legt eine neue Sprache an (Kopie der englischen Texte als Startpunkt)

Aufruf / usage:  python3 tools/i18n.py build | check | status | new-language CODE [NAME]
Siehe / see docs/en/TRANSLATING.md / docs/de/TRANSLATING.md
"""
import argparse
import importlib.util
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "i18n"
REFERENCE = "en"          # Referenzsprache: jede Sprache braucht genau deren Schlüssel; Rückfall bei fehlendem Text
FALLBACKS = ("en", "de")  # Rückfallkette nach der gewählten Sprache
DEFAULT_FIRMWARE = "de"   # Sprache der Firmware, wenn kein ROLLO_LANG_xx gesetzt ist
DEFAULT_README = "de"     # README.md / rollo-gateway.conf.example gehören zu dieser Sprache, andere: README.<code>.md
LANG_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]+)?$")
PREFIXES = ("svg.", "gw.", "iob.", "fw.", "meta.")

PY_BEGIN = "# >>> BEGIN GENERATED TEXTS (tools/i18n.py) - do not edit by hand >>>"
PY_END = "# <<< END GENERATED TEXTS <<<"
JS_BEGIN = "// >>> BEGIN GENERATED TEXTS (tools/i18n.py) - do not edit by hand >>>"
JS_END = "// <<< END GENERATED TEXTS <<<"
LANG_BEGIN = "<!-- i18n:languages:begin -->"
LANG_END = "<!-- i18n:languages:end -->"

# Kurze Textteile in den Sketches, die nicht übersetzt werden müssen (Maschinen-Token, Einheiten, Zahlen)
NEUTRAL_LITERALS = {"RX ", "OK", "UL;", "0x", "(+ ", "  -> ", "  = ", " / ", " dBm  ", " MHz  ", " MHz (", " dBm).", " us  x", "  ~", "  ", " "}


# ------------------------------------------------------------------------------------------ Katalog
def load_catalogs():
    cats = {}
    for p in sorted(I18N.glob("*.json")):
        lang = p.stem
        cats[lang] = json.loads(p.read_text(encoding="utf-8"))
    return cats


def languages(cats):
    order = [l for l in ("de", "en") if l in cats]
    return order + sorted(l for l in cats if l not in order)


def lookup(cats, lang, key):
    for l in (lang,) + FALLBACKS:
        if key in cats.get(l, {}):
            return cats[l][key]
    return None


def placeholders(text):
    return set(re.findall(r"\{(\w+)\}", text))


def make_T(cats, lang):
    def T(key, **kw):
        text = lookup(cats, lang, key)
        if text is None:
            raise KeyError(f"Schlüssel fehlt im Katalog / key missing in catalog: {key}")
        return text.format(**kw) if kw else text
    return T


def keys_with(cats, prefix):
    return sorted({k for c in cats.values() for k in c if k.startswith(prefix)})


# ------------------------------------------------------------------------------------------ Erzeugung
def c_string(text, key):
    if not all(32 <= ord(ch) < 127 for ch in text):
        bad = sorted({ch for ch in text if not 32 <= ord(ch) < 127})
        raise ValueError(f"Firmware-Text {key} enthält Nicht-ASCII-Zeichen {bad}: Der Serielle Monitor zeigt nur ASCII sicher an.")
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def macro_name(key):
    return "T_" + re.sub(r"[^A-Za-z0-9]+", "_", key[3:]).upper()


def firmware_header(cats):
    langs = languages(cats)
    keys = keys_with(cats, "fw.")
    names = {}
    for k in keys:
        m = macro_name(k)
        if m in names:
            raise ValueError(f"Makroname doppelt: {m} ({names[m]} und {k})")
        names[m] = k
    out = ["// GENERIERT von tools/i18n.py aus i18n/*.json - nicht von Hand ändern! / GENERATED - do not edit by hand!",
           "// Sprache wählen / choose language: #define ROLLO_LANG_EN (vor dem Include / before the include), Standard / default: "
           + default_firmware_label(cats),
           "#pragma once", ""]
    others = [l for l in langs if l != DEFAULT_FIRMWARE]
    first = True
    for lang in others:
        out.append(f"{'#if' if first else '#elif'} defined(ROLLO_LANG_{re.sub(r'[^A-Za-z0-9]', '_', lang).upper()})")
        first = False
        for k in keys:
            out.append(f"#define {macro_name(k)} {c_string(lookup(cats, lang, k), k)}")
    out.append("#else  // " + DEFAULT_FIRMWARE if not first else "// " + DEFAULT_FIRMWARE)
    for k in keys:
        out.append(f"#define {macro_name(k)} {c_string(lookup(cats, DEFAULT_FIRMWARE, k), k)}")
    if not first:
        out.append("#endif")
    return "\n".join(out) + "\n"


def default_firmware_label(cats):
    return f"{DEFAULT_FIRMWARE} ({cats.get(DEFAULT_FIRMWARE, {}).get('meta.language_name', DEFAULT_FIRMWARE)})"


def texts_block(cats, prefix, style):
    """Textblock für Python (style='py') oder JavaScript (style='js')."""
    langs = languages(cats)
    lines = []
    if style == "py":
        lines.append("TEXTS = {")
        for lang in langs:
            lines.append(f"    {lang!r}: {{")
            for k in sorted(k for k in cats[lang] if k.startswith(prefix)):
                lines.append(f"        {k!r}: {json.dumps(cats[lang][k], ensure_ascii=False)},")
            lines.append("    },")
        lines.append("}")
    else:
        lines.append("const TEXTS = {")
        for lang in langs:
            lines.append(f"    {json.dumps(lang)}: {{")
            for k in sorted(k for k in cats[lang] if k.startswith(prefix)):
                lines.append(f"        {json.dumps(k)}: {json.dumps(cats[lang][k], ensure_ascii=False)},")
            lines.append("    },")
        lines.append("};")
    return "\n".join(lines)


def replace_region(text, begin, end, body, path):
    pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise ValueError(f"Markierungen fehlen in {path}: {begin}")
    return pattern.sub(lambda m: f"{begin}\n{body}\n{end}", text, count=1)


def load_svg_module():
    spec = importlib.util.spec_from_file_location("make_svgs", ROOT / "tools" / "make_svgs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def language_switch_block(cats, lang, target_for):
    parts = []
    for l in languages(cats):
        name = cats[l].get("meta.language_name", l)
        parts.append(f"**{name}**" if l == lang else f"[{name}]({target_for(l)})")
    return " · ".join(parts)


def apply_switch(text, block):
    pattern = re.compile(re.escape(LANG_BEGIN) + r".*?" + re.escape(LANG_END), re.S)
    return pattern.sub(lambda m: f"{LANG_BEGIN}\n{block}\n{LANG_END}", text, count=1) if pattern.search(text) else text


def readme_path(lang, base=None):
    base = base or ROOT
    return base / ("README.md" if lang == DEFAULT_README else f"README.{lang}.md")


def conf_path(lang):
    p = ROOT / "gateway" / "rollo-gateway.conf.example"
    return p if lang == DEFAULT_README else p.with_name(p.name + f".{lang}")


def doc_set(lang):
    """Alle übersetzbaren Dokumente einer Sprache: {Bezeichnung: Pfad}."""
    files = {}
    ddir = ROOT / "docs" / lang
    if ddir.is_dir():
        for p in sorted(ddir.glob("*.md")):
            files[f"docs/{p.name}"] = p
    files["README"] = readme_path(lang)
    files["firmware/libraries/RCSwitch/README"] = readme_path(lang, ROOT / "firmware" / "libraries" / "RCSwitch")
    files["gateway/rollo-gateway.conf.example"] = conf_path(lang)
    return files


def doc_target(lang, key):
    """Zielpfad eines Dokuments in einer Sprache, auch wenn es noch nicht existiert."""
    if key.startswith("docs/"):
        return ROOT / "docs" / lang / key[5:]
    if key == "README":
        return readme_path(lang)
    if key == "firmware/libraries/RCSwitch/README":
        return readme_path(lang, ROOT / "firmware" / "libraries" / "RCSwitch")
    return conf_path(lang)


def switch_target(lang_from, key, path, l):
    """Relativer Link vom Dokument (lang_from, key) zur Version in Sprache l."""
    if key.startswith("docs/"):
        return f"../{l}/{key[5:]}"
    return readme_path(l).name


def artifacts(cats):
    """Alle erzeugten Dateien: {Pfad: Inhalt}."""
    out = {}
    header = firmware_header(cats)
    for ino in sorted((ROOT / "firmware").glob("*/*.ino")):
        out[ino.parent / "rollo_i18n.h"] = header
    for path, prefix, style, begin, end in ((ROOT / "gateway" / "rollo_mqtt_gateway.py", "gw.", "py", PY_BEGIN, PY_END),
                                            (ROOT / "iobroker" / "rollo_mqtt.js", "iob.", "js", JS_BEGIN, JS_END)):
        out[path] = replace_region(path.read_text(encoding="utf-8"), begin, end, texts_block(cats, prefix, style), path)
    svg = load_svg_module()
    for lang in languages(cats):
        for name, content in svg.render_all(make_T(cats, lang)).items():
            out[ROOT / "docs" / "images" / f"{name}.{lang}.svg"] = content
    for lang in languages(cats):                       # Sprachumschalter in den Dokumenten
        for key, path in doc_set(lang).items():
            if path.exists() and key != "gateway/rollo-gateway.conf.example":
                text = path.read_text(encoding="utf-8")
                block = language_switch_block(cats, lang, lambda l, key=key, lang=lang, path=path: switch_target(lang, key, path, l))
                out[path] = apply_switch(text, block)
    return out


def cmd_build(cats):
    n = 0
    for path, content in artifacts(cats).items():
        old = path.read_text(encoding="utf-8") if path.exists() else None
        if old != content:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            print("geschrieben / written:", path.relative_to(ROOT))
            n += 1
    print(f"{n} Dateien aktualisiert / files updated")
    return 0


# ------------------------------------------------------------------------------------------ Prüfung
def fingerprint(text):
    in_code, heads, codes, rows, images, links = False, Counter(), 0, 0, 0, 0
    for line in text.splitlines():
        if line.strip().startswith("```"):
            codes += not in_code
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^(#{1,6})\s", line)
        if m:
            heads[len(m.group(1))] += 1
        rows += line.lstrip().startswith("|")
        images += len(re.findall(r"!\[[^\]]*\]\(", line))
        links += len(re.findall(r"(?<!!)\[[^\]]*\]\([^)]+\)", line))
    return {"Überschriften/headings": dict(sorted(heads.items())), "Codeblöcke/code blocks": codes, "Tabellenzeilen/table rows": rows,
            "Bilder/images": images, "Links": links}


def conf_vars(text):
    found = re.findall(r"^#?([A-Z][A-Z0-9_]*=.*)$", text, flags=re.M)
    return sorted("ROLLO_LANGUAGE=*" if v.startswith("ROLLO_LANGUAGE=") else v for v in found)   # Sprachwert je Datei verschieden


def slug(h):
    s = re.sub(r"[^\w\- äöüß]", "", h.strip().lower())
    return s.replace(" ", "-")


def check_links(errors):
    anchors = {}
    for md in ROOT.rglob("*.md"):
        anchors[md.resolve()] = {slug(m.group(1)) for m in re.finditer(r"^#{1,6}\s+(.*)$", md.read_text(encoding="utf-8"), flags=re.M)}
    for md in ROOT.rglob("*.md"):
        text = re.sub(r"```.*?```", "", md.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"!?\[[^\]]*\]\(([^)\s]+)\)", text):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path, _, frag = target.partition("#")
            dest = (md.parent / path).resolve() if path else md.resolve()
            if not dest.exists():
                errors.append(f"{md.relative_to(ROOT)}: Link-Ziel fehlt / link target missing: {target}")
            elif frag and dest.suffix == ".md" and frag not in anchors.get(dest, set()):
                errors.append(f"{md.relative_to(ROOT)}: Anker fehlt / anchor missing: {target}")


def used_keys(path, pattern):
    return set(re.findall(pattern, path.read_text(encoding="utf-8")))


def cmd_check(cats):
    errors, warnings = [], []
    if REFERENCE not in cats:
        sys.exit(f"Referenzsprache {REFERENCE} fehlt / reference language missing")
    ref = cats[REFERENCE]
    langs = languages(cats)

    # 1. Katalog
    for lang in langs:
        if not LANG_RE.match(lang):
            errors.append(f"i18n/{lang}.json: ungültiger Sprachcode / invalid language code")
        cat = cats[lang]
        for key in sorted(set(ref) - set(cat)):
            errors.append(f"i18n/{lang}.json: Schlüssel fehlt / missing key: {key}")
        for key in sorted(set(cat) - set(ref)):
            errors.append(f"i18n/{lang}.json: unbekannter Schlüssel / unknown key (nicht in {REFERENCE}.json): {key}")
        for key, text in cat.items():
            if not isinstance(text, str) or not text.strip():
                errors.append(f"i18n/{lang}.json: leerer Text / empty text: {key}")
                continue
            if key in ref and placeholders(text) != placeholders(ref[key]):
                errors.append(f"i18n/{lang}.json: Platzhalter {sorted(placeholders(text))} statt {sorted(placeholders(ref[key]))} in {key}")
            if key.startswith("fw."):
                bad = sorted({c for c in text if not 32 <= ord(c) < 127})
                if bad:
                    errors.append(f"i18n/{lang}.json: {key} enthält Nicht-ASCII-Zeichen {bad} (Firmware-Texte nur ASCII)")
                if key.startswith("fw.err.") and not text.startswith("ERR:"):
                    errors.append(f"i18n/{lang}.json: {key} muss mit \"ERR:\" beginnen (das Gateway erkennt Fehlermeldungen daran)")
            if not key.startswith(PREFIXES):
                errors.append(f"i18n/{lang}.json: Schlüssel ohne bekanntes Präfix {PREFIXES}: {key}")

    # 2. Verwendung der Schlüssel im Code
    gw = ROOT / "gateway" / "rollo_mqtt_gateway.py"
    iob = ROOT / "iobroker" / "rollo_mqtt.js"
    svg = ROOT / "tools" / "make_svgs.py"
    used = {"gw.": used_keys(gw, r"""\b[th]\(\s*["'](gw\.[\w.]+)["']"""),
            "iob.": set(re.findall(r"""['"](iob\.[\w.]+)['"]""", re.sub(re.escape(JS_BEGIN) + r".*?" + re.escape(JS_END), "", iob.read_text(encoding="utf-8"), flags=re.S))),
            "svg.": used_keys(svg, r"""\bT\(\s*["'](svg\.[\w.]+)["']""")}
    macros = {}
    for ino in (ROOT / "firmware").glob("*/*.ino"):
        macros[ino.name] = used_keys(ino, r"\b(T_[A-Z0-9_]+)\b")
    macro_to_key = {macro_name(k): k for k in keys_with(cats, "fw.")}
    used["fw."] = set()
    for name, ms in macros.items():
        for m in ms:
            if m in macro_to_key:
                used["fw."].add(macro_to_key[m])
            else:
                errors.append(f"{name}: Makro {m} hat keinen Schlüssel im Katalog / macro without catalog key")
    for prefix, keys in used.items():
        for k in sorted(keys - set(ref)):
            errors.append(f"Code verwendet unbekannten Schlüssel / code uses unknown key: {k}")
        for k in sorted(k for k in ref if k.startswith(prefix) and k not in keys):
            warnings.append(f"Schlüssel wird nirgends verwendet / key unused: {k}")

    # 2b. Gateway: lokale Namen t/h duerfen die Uebersetzungsfunktionen nicht verdecken
    import ast
    tree = ast.parse(gw.read_text(encoding="utf-8"))
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            local = {a.arg for a in fn.args.args + fn.args.kwonlyargs} | {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            calls = {n.func.id for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
            for name in ("t", "h"):
                if name in local and name in calls:
                    errors.append(f"gateway/rollo_mqtt_gateway.py: in {fn.name}() verdeckt eine lokale Variable die Funktion {name}() - bitte umbenennen / local variable shadows {name}()")

    # 3. fest eingebaute Texte in den Sketches
    for ino in sorted((ROOT / "firmware").glob("*/*.ino")):
        for m in re.finditer(r'F\("((?:[^"\\]|\\.)*)"\)', ino.read_text(encoding="utf-8")):
            lit = m.group(1)
            if lit not in NEUTRAL_LITERALS and re.search(r"[A-Za-zÄÖÜäöüß]{4,}", lit):
                warnings.append(f"{ino.name}: fest eingebauter Text, nicht im Katalog / hard-coded text: {lit[:60]}")

    # 4. erzeugte Dateien aktuell?
    try:
        for path, content in artifacts(cats).items():
            old = path.read_text(encoding="utf-8") if path.exists() else None
            if old is not None and path.suffix == ".svg":      # Dateisysteme/Werkzeuge hängen mitunter Herkunfts-Metadaten (C2PA) an
                old = re.sub(r"<metadata><c2pa:manifest>.*?</c2pa:manifest></metadata>", "", old, flags=re.S).replace(' xmlns:c2pa="http://c2pa.org/manifest"', "")
            if old != content:
                errors.append(f"{path.relative_to(ROOT)}: nicht aktuell - 'python3 tools/i18n.py build' ausführen / out of date")
    except (ValueError, KeyError) as exc:
        errors.append(f"Erzeugung fehlgeschlagen / generation failed: {exc}")

    # 5. Dokumente
    ref_docs = doc_set(REFERENCE)
    ref_prints = {k: fingerprint(p.read_text(encoding="utf-8")) for k, p in ref_docs.items() if k != "gateway/rollo-gateway.conf.example" and p.exists()}
    for key, p in ref_docs.items():
        if not p.exists():
            errors.append(f"Referenzdokument fehlt / reference document missing: {p.relative_to(ROOT)}")
    for lang in langs:
        if lang == REFERENCE:
            continue
        for key, ref_path in ref_docs.items():
            path = doc_target(lang, key)
            if not path.exists():
                errors.append(f"[{lang}] Dokument fehlt / document missing: {key} (erwartet / expected: {path.relative_to(ROOT)})")
                continue
            if key == "gateway/rollo-gateway.conf.example":
                if conf_vars(path.read_text(encoding="utf-8")) != conf_vars(ref_path.read_text(encoding="utf-8")):
                    errors.append(f"[{lang}] {path.relative_to(ROOT)}: Variablen/Werte weichen von {ref_path.name} ab / variables differ")
                continue
            fp = fingerprint(path.read_text(encoding="utf-8"))
            for what, value in fp.items():
                if value != ref_prints[key][what]:
                    errors.append(f"[{lang}] {path.relative_to(ROOT)}: {what} = {value}, Referenz / reference = {ref_prints[key][what]} (Übersetzung veraltet? / translation outdated?)")
        extra = (ROOT / "docs" / lang)
        if extra.is_dir():
            for p in extra.glob("*.md"):
                if f"docs/{p.name}" not in ref_docs:
                    errors.append(f"{p.relative_to(ROOT)}: Dokument gibt es in {REFERENCE} nicht / no counterpart in {REFERENCE}")
    for lang in langs:                                           # Bilder und Sprachumschalter
        for key, path in doc_set(lang).items():
            if not path.exists() or key == "gateway/rollo-gateway.conf.example":
                continue
            text = path.read_text(encoding="utf-8")
            if LANG_BEGIN not in text or LANG_END not in text:
                errors.append(f"{path.relative_to(ROOT)}: Markierungen für den Sprachumschalter fehlen / language switch markers missing")
            for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]*images/[^)\s]+)\)", text):
                img = m.group(1)
                if not img.endswith(f".{lang}.svg"):
                    errors.append(f"{path.relative_to(ROOT)}: Bild {img} hat nicht die Sprache {lang} / image in wrong language")
    check_links(errors)

    for w in warnings:
        print("Warnung / warning:", w)
    for e in errors:
        print("FEHLER / ERROR:", e)
    print(f"{len(errors)} Fehler / errors, {len(warnings)} Warnungen / warnings; Sprachen / languages: {', '.join(langs)}")
    return 1 if errors else 0


# ------------------------------------------------------------------------------------------ Status
def cmd_status(cats):
    ref = cats[REFERENCE]
    print(f"Referenz / reference: {REFERENCE} ({len(ref)} Schlüssel / keys)\n")
    print(f"{'Sprache':10s} {'Katalog':>9s}  " + "  ".join(f"{p[:-1]:>4s}" for p in PREFIXES) + "   Dokumente / documents")
    ref_docs = doc_set(REFERENCE)
    for lang in languages(cats):
        cat = cats[lang]
        total = sum(1 for k in ref if k in cat)
        cols = []
        for p in PREFIXES:
            n = sum(1 for k in ref if k.startswith(p))
            have = sum(1 for k in ref if k.startswith(p) and k in cat)
            cols.append(f"{have}/{n}".rjust(4 + 3))
        docs = doc_set(lang)
        have_docs = sum(1 for k in ref_docs if k in docs and docs[k].exists())
        print(f"{lang:10s} {total:4d}/{len(ref):<4d}  " + " ".join(cols) + f"   {have_docs}/{len(ref_docs)}  ({cat.get('meta.language_name', '?')})")
    return 0


# ------------------------------------------------------------------------------------------ Neue Sprache
def cmd_new_language(cats, code, name):
    if not LANG_RE.match(code):
        sys.exit("Ungültiger Sprachcode (z.B. fr, es, pt-BR) / invalid language code")
    if code in cats:
        sys.exit(f"Sprache {code} existiert bereits / language already exists")
    data = dict(cats[REFERENCE])
    data["meta.language_name"] = name or code
    (I18N / f"{code}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    created = [f"i18n/{code}.json"]
    ddir = ROOT / "docs" / code
    ddir.mkdir(exist_ok=True)
    for key, src in doc_set(REFERENCE).items():
        dst = doc_target(code, key)
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = src.read_text(encoding="utf-8").replace(f".{REFERENCE}.svg", f".{code}.svg")
        dst.write_text(text, encoding="utf-8")
        created.append(str(dst.relative_to(ROOT)))
    cats = load_catalogs()
    cmd_build(cats)
    print("\nAngelegt / created:\n  " + "\n  ".join(created))
    print("\nNächste Schritte / next steps:\n"
          f"  1. i18n/{code}.json übersetzen (Texte stehen zunächst noch auf Englisch) / translate the texts\n"
          f"  2. die kopierten Dokumente übersetzen (docs/{code}/, README.{code}.md, ...) / translate the copied documents\n"
          "  3. python3 tools/i18n.py build   und   python3 tools/i18n.py check")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("check")
    sub.add_parser("status")
    nl = sub.add_parser("new-language")
    nl.add_argument("code")
    nl.add_argument("name", nargs="?")
    args = ap.parse_args()
    cats = load_catalogs()
    if args.cmd == "build":
        return cmd_build(cats)
    if args.cmd == "check":
        return cmd_check(cats)
    if args.cmd == "status":
        return cmd_status(cats)
    return cmd_new_language(cats, args.code, args.name)


if __name__ == "__main__":
    sys.exit(main())
