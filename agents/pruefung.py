"""Automatische Prüfung durch Code (nicht durch KI): Fakten-IDs, Bezüge, erfundene Zahlen."""
from __future__ import annotations

import re

from .fakten import Faktenblatt

ZAHL = re.compile(r"(?<![A-Za-z_\d])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)")


def zahl_lesen(text: str) -> float:
    """'8.034' → 8034, '30,7' → 30.7, '30.7' → 30.7, '1.234,5' → 1234.5"""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", text):
        return float(text.replace(".", "").replace(",", "."))
    return float(text.replace(",", "."))


def zahlen_in(text: str) -> list[float]:
    return [zahl_lesen(z) for z in ZAHL.findall(text)]


def erlaubte_zahlen(fb: Faktenblatt) -> set[float]:
    erlaubt = set()
    for f in fb.fakten:
        erlaubt.update(zahlen_in(f.text))
        for w in f.werte.values():
            if isinstance(w, (int, float)):
                erlaubt.add(float(w))
        if f.hebel:
            erlaubt.add(float(f.hebel["pro_jahr"]))
    for w in fb.annahmen.values():
        if isinstance(w, (int, float)):
            erlaubt.add(float(w))
    return erlaubt


def _belegt(x: float, erlaubt: set[float]) -> bool:
    if x <= 12:            # kleine Zahlen (Anzahl Schritte, Maßnahmen …) nicht prüfen
        return True
    for e in erlaubt:
        if abs(x - e) <= max(0.051, abs(e) * 0.03) or round(e) == x:
            return True
    return False


def _texte(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [t for k, v in obj.items() if k not in ("id", "zu", "fakten", "zu_ursachen", "hebel_fakt",
                                                       "reduktion_prozent") for t in _texte(v)]
    if isinstance(obj, list):
        return [t for v in obj for t in _texte(v)]
    return []


def pruefe(fb: Faktenblatt, analyse: dict, ursachen: dict, empfehlung: dict) -> list[dict]:
    """Gibt eine Liste von Befunden zurück: {"schwere": "fehler"|"hinweis", "an": …, "text": …}."""
    befunde = []
    ids = fb.nach_id()
    erlaubt = erlaubte_zahlen(fb)

    def b(schwere, an, text):
        befunde.append({"schwere": schwere, "an": an, "text": text})

    a_ids = set()
    for a in analyse.get("auffaelligkeiten", []):
        a_ids.add(a.get("id"))
        if not a.get("fakten"):
            b("fehler", "analyse", f"{a.get('id')}: keine Fakten-ID angegeben")
        for f in a.get("fakten", []):
            if f not in ids:
                b("fehler", "analyse", f"{a.get('id')}: Fakt {f} gibt es nicht")
    if not 3 <= len(a_ids) <= 5:
        b("hinweis", "analyse", f"{len(a_ids)} Auffälligkeiten statt 3 bis 5")

    u_ids = set()
    for u in ursachen.get("ursachen", []):
        u_ids.add(u.get("id"))
        if u.get("zu") not in a_ids:
            b("fehler", "ursachen", f"{u.get('id')}: bezieht sich auf unbekannte Auffälligkeit {u.get('zu')}")
        for f in u.get("fakten", []):
            if f not in ids:
                b("fehler", "ursachen", f"{u.get('id')}: Fakt {f} gibt es nicht")
        if u.get("sicherheit") not in ("hoch", "mittel", "niedrig"):
            b("hinweis", "ursachen", f"{u.get('id')}: Sicherheit fehlt oder ungültig")
    fehlend = a_ids - {u.get("zu") for u in ursachen.get("ursachen", [])}
    if fehlend:
        b("hinweis", "ursachen", f"Keine Ursache für: {', '.join(sorted(fehlend))}")

    emps = empfehlung.get("empfehlungen", [])
    if len(emps) != 3:
        b("fehler", "empfehlung", f"{len(emps)} Empfehlungen statt genau 3")
    for e in emps:
        h = e.get("hebel_fakt")
        if h not in ids or not ids[h].hebel:
            b("fehler", "empfehlung", f"{e.get('id')}: hebel_fakt {h} ist kein Fakt mit [HEBEL]")
        try:
            r = float(e.get("reduktion_prozent"))
            if not 1 <= r <= 60:
                b("fehler", "empfehlung", f"{e.get('id')}: reduktion_prozent {r} unrealistisch (erlaubt 5–50)")
        except (TypeError, ValueError):
            b("fehler", "empfehlung", f"{e.get('id')}: reduktion_prozent fehlt")
        for u in e.get("zu_ursachen", []):
            if u not in u_ids:
                b("hinweis", "empfehlung", f"{e.get('id')}: unbekannte Ursache {u}")
        if re.search(r"\d\s*(€|Euro|EUR)", " ".join(_texte(e))):
            b("hinweis", "empfehlung", f"{e.get('id')}: nennt selbst Euro-Beträge (rechnet das Programm)")

    for an, obj in (("analyse", analyse), ("ursachen", ursachen), ("empfehlung", empfehlung)):
        if any("×" in t or re.search(r"\d\s*[x*]\s*\d", t) for t in _texte(obj)):
            b("fehler", an, "Enthält eigene Rechnungen (×) – Zahlen nur aus dem Faktenblatt übernehmen")
        fremd = sorted({x for t in _texte(obj) for x in zahlen_in(t) if not _belegt(x, erlaubt)})
        if fremd:
            b("fehler", an, "Zahlen ohne Beleg im Faktenblatt: " + ", ".join(f"{x:g}" for x in fremd[:8]))
    return befunde


def ersparnis(fb: Faktenblatt, empfehlung: dict) -> list[dict]:
    """Rechnet die Ersparnis jeder Empfehlung aus – mit Python, nicht mit der KI."""
    ids = fb.nach_id()
    satz = fb.annahmen["stundensatz_eur"]
    ergebnis = []
    for e in empfehlung.get("empfehlungen", []):
        f = ids.get(e.get("hebel_fakt"))
        try:
            r = float(e.get("reduktion_prozent", 0)) / 100
        except (TypeError, ValueError):
            r = 0
        if not f or not f.hebel:
            ergebnis.append({"id": e.get("id"), "art": None})
            continue
        menge = f.hebel["pro_jahr"] * r
        if f.hebel["art"] == "arbeitsstunden":
            ergebnis.append({"id": e.get("id"), "art": "arbeitsstunden", "stunden_pro_jahr": round(menge),
                             "eur_pro_jahr": round(menge * satz, -2), "rechnung":
                             f"{f.hebel['pro_jahr']:,.0f} h × {r:.0%} × {satz:.0f} €/h".replace(",", ".")})
        else:
            ergebnis.append({"id": e.get("id"), "art": "wartetage", "wartetage_pro_jahr": round(menge),
                             "rechnung": f"{f.hebel['pro_jahr']:,.0f} Wartetage × {r:.0%}".replace(",", ".")})
    return ergebnis
