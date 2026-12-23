"""Erzeugt aus dem Ergebnis des Beraterteams einen Bericht (Markdown) und ein Protokoll (JSON)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .fakten import de
from .team import Ergebnis


def _zellen(text) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def bericht_markdown(e: Ergebnis) -> str:
    fb = e.faktenblatt
    ids = fb.nach_id()
    sp = {s["id"]: s for s in e.ersparnis}
    z = []
    z.append(f"# KI-Beraterbericht: {fb.titel}")
    z.append(f"_Erstellt am {datetime.now():%d.%m.%Y %H:%M} · Modell: `{e.modell}` · "
             f"Runden: {e.runden} · Qualitätskontrolle: **{e.kontrolle.get('urteil', '–')}**_\n")
    z.append("> Alle Zahlen stammen aus dem Faktenblatt (von Python berechnet, Verweise wie F07 im Anhang). "
             "Die KI interpretiert nur. Ersparnisse sind Schätzungen auf Basis der genannten Annahmen.\n")

    z.append("## Kernaussage")
    z.append(e.empfehlung.get("kernaussage", "–") + "\n")

    z.append("## Empfehlungen")
    z.append("| # | Empfehlung | Ansatzpunkt | Annahme | Geschätzte Wirkung pro Jahr |")
    z.append("|---|---|---|---|---|")
    summe = 0
    for emp in e.empfehlung.get("empfehlungen", []):
        s = sp.get(emp.get("id"), {})
        if s.get("art") == "arbeitsstunden":
            wirkung = f"{de(s['stunden_pro_jahr'])} Arbeitsstunden ≈ **{de(s['eur_pro_jahr'])} €**"
            summe += s["eur_pro_jahr"]
        elif s.get("art") == "wartetage":
            wirkung = f"{de(s['wartetage_pro_jahr'])} Wartetage weniger (Summe aller Fälle)"
        else:
            wirkung = "–"
        z.append(f"| {emp.get('id')} | **{_zellen(emp.get('titel'))}** | {emp.get('hebel_fakt')} | "
                 f"−{emp.get('reduktion_prozent')} % | {wirkung} |")
    if summe:
        z.append(f"\n**Geschätzte Ersparnis an Arbeitszeit zusammen: ca. {de(summe)} € pro Jahr** "
                 f"(Annahmen: {de(fb.annahmen['minuten_pro_ausfuehrung'])} Min. pro Ausführung, "
                 f"{de(fb.annahmen['stundensatz_eur'])} €/h).")
    z.append("")
    for emp in e.empfehlung.get("empfehlungen", []):
        s = sp.get(emp.get("id"), {})
        z.append(f"### {emp.get('id')} – {emp.get('titel')}")
        z.append(emp.get("massnahme", ""))
        z.append(f"\n- **Warum diese Annahme (−{emp.get('reduktion_prozent')} %):** {emp.get('begruendung_annahme', '–')}")
        if s.get("rechnung"):
            z.append(f"- **Rechnung (Programm):** {s['rechnung']}")
        z.append(f"- **Bezug zu Ursachen:** {', '.join(emp.get('zu_ursachen', [])) or '–'}")
        z.append(f"- **Risiko:** {emp.get('risiko', '–')}")
        if emp.get("umsetzung"):
            z.append("- **Umsetzung:**")
            z += [f"  {i}. {schritt}" for i, schritt in enumerate(emp["umsetzung"], 1)]
        z.append("")

    z.append("## Auffälligkeiten")
    for a in e.analyse.get("auffaelligkeiten", []):
        z.append(f"### {a.get('id')} – {a.get('titel')}")
        z.append(f"{a.get('beschreibung', '')} _(Belege: {', '.join(a.get('fakten', []))})_")
        if a.get("business_frage"):
            z.append(f"\n**Frage ans Management:** {a['business_frage']}")
        z.append("")

    z.append("## Ursachen")
    z.append("| # | Zu | Vermutung | Sicherheit | So prüfen |")
    z.append("|---|---|---|---|---|")
    for u in e.ursachen.get("ursachen", []):
        z.append(f"| {u.get('id')} | {u.get('zu')} | {_zellen(u.get('vermutung'))} "
                 f"_({', '.join(u.get('fakten', []))})_ | {u.get('sicherheit')} | {_zellen(u.get('pruefschritt'))} |")

    z.append("\n## Qualitätskontrolle")
    z.append(f"**Urteil des Kontroll-Agenten:** {e.kontrolle.get('urteil')} – {e.kontrolle.get('bewertung', '')}")
    if e.kontrolle.get("kritik"):
        z.append("\nOffene Kritikpunkte:")
        z += [f"- ({k.get('an')}) {k.get('punkt')} → {k.get('vorschlag')}" for k in e.kontrolle["kritik"]]
    z.append(f"\n**Automatische Prüfung (Code):** " +
             ("keine Befunde ✅" if not e.befunde else f"{len(e.befunde)} Befund(e)"))
    z += [f"- {'❌' if b['schwere'] == 'fehler' else 'ℹ️'} ({b['an']}) {b['text']}" for b in e.befunde]

    z.append("\n## Anhang: Faktenblatt")
    z.append(f"Annahmen: {de(fb.annahmen['minuten_pro_ausfuehrung'])} Min. pro Ausführung, "
             f"{de(fb.annahmen['stundensatz_eur'])} €/h, Zeitraum {de(fb.annahmen['jahre'], 2)} Jahre.\n")
    z.append("| ID | Art | Fakt |")
    z.append("|---|---|---|")
    z += [f"| {f.id} | {f.kategorie} | {_zellen(f.text)} |" for f in fb.fakten]

    v = e.verbrauch
    z.append(f"\n_Technik: {v['aufrufe']} KI-Aufrufe, {de(v['eingabe_tokens'])} Eingabe- und "
             f"{de(v['ausgabe_tokens'])} Ausgabe-Tokens, {de(v['sekunden'])} Sekunden._")
    return "\n".join(z)


def speichern(e: Ergebnis, ordner: str | Path = "reports") -> tuple[Path, Path]:
    """Speichert Bericht (.md) und vollständiges Protokoll (.json) – so ist jeder Schritt nachvollziehbar."""
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    stempel = datetime.now().strftime("%Y-%m-%d_%H%M")
    md = ordner / f"ki_bericht_{stempel}.md"
    js = ordner / f"ki_protokoll_{stempel}.json"
    md.write_text(bericht_markdown(e), encoding="utf-8")
    js.write_text(json.dumps({
        "modell": e.modell, "runden": e.runden, "verbrauch": e.verbrauch,
        "faktenblatt": e.faktenblatt.als_dict(), "analyse": e.analyse, "ursachen": e.ursachen,
        "empfehlung": e.empfehlung, "kontrolle": e.kontrolle, "befunde": e.befunde,
        "ersparnis": e.ersparnis, "protokoll": e.protokoll,
    }, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return md, js
