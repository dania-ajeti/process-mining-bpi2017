"""KI-Beraterteam von der Kommandozeile starten.

Beispiele (im Projektordner):
    .venv/bin/python -m agents --beispiel                                  # BPI 2017, lokales Modell (Ollama)
    .venv/bin/python -m agents --beispiel --anbieter attrappe              # Testlauf ohne KI
    .venv/bin/python -m agents --beispiel --anbieter anthropic             # volle Leistung (API-Key nötig)
    .venv/bin/python -m agents --datei daten.csv --fall Nr --schritt Aktivität --zeit Datum
"""
from __future__ import annotations

import argparse
from pathlib import Path

from pmtool import Spalten, lade_datei

from .bericht import speichern
from .fakten import erstelle_faktenblatt
from .modell import Modell
from .team import BeraterTeam

ORDNER = Path(__file__).resolve().parent.parent
BEISPIEL = ORDNER / "data" / "raw" / "BPI Challenge 2017.xes.gz"
BEISPIEL_CACHE = ORDNER / "data" / "processed" / "bpi2017.parquet"
BPI = dict(fall="case:concept:name", schritt="concept:name", zeit="time:timestamp",
           ressource="org:resource", lifecycle="lifecycle:transition")
BPI_ERGEBNIS = ["A_Pending", "A_Denied", "A_Cancelled"]


def lade_beispiel():
    import pandas as pd
    if BEISPIEL_CACHE.exists():
        return pd.read_parquet(BEISPIEL_CACHE)
    print("Lade BPI 2017 (beim ersten Mal 1–3 Minuten) …")
    df = lade_datei(str(BEISPIEL), BEISPIEL.name)
    BEISPIEL_CACHE.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(BEISPIEL_CACHE)
    return df


def main():
    p = argparse.ArgumentParser(description="KI-Beraterteam für Process Mining")
    p.add_argument("--beispiel", action="store_true", help="Kreditanträge BPI 2017 verwenden")
    p.add_argument("--datei", help="eigener Event Log (CSV, Excel, Parquet, XES)")
    p.add_argument("--fall"), p.add_argument("--schritt"), p.add_argument("--zeit")
    p.add_argument("--ressource"), p.add_argument("--lifecycle")
    p.add_argument("--lifecycle-werte", default="complete", help="z. B. complete")
    p.add_argument("--ergebnis", help="Ergebnis-Schritte, mit Komma getrennt (z. B. Bezahlt,Storniert)")
    p.add_argument("--titel", default=None)
    p.add_argument("--anbieter", default=None, help="ollama (Standard), anthropic, openai, attrappe")
    p.add_argument("--modell", default=None, help="z. B. qwen2.5:7b oder claude-sonnet-5-5")
    p.add_argument("--stundensatz", type=float, default=45)
    p.add_argument("--minuten", type=float, default=10, help="Minuten pro wiederholter Ausführung")
    p.add_argument("--runden", type=int, default=2, help="max. Überarbeitungsrunden")
    p.add_argument("--ausgabe", default=str(ORDNER / "reports"))
    a = p.parse_args()

    if a.beispiel:
        df, sp = lade_beispiel(), Spalten(**BPI)
        ergebnis, titel = BPI_ERGEBNIS, a.titel or "Kreditanträge einer Bank (BPI Challenge 2017)"
    elif a.datei:
        if not (a.fall and a.schritt and a.zeit):
            p.error("--fall, --schritt und --zeit angeben")
        df = lade_datei(a.datei, a.datei)
        sp = Spalten(a.fall, a.schritt, a.zeit, a.ressource, a.lifecycle)
        ergebnis, titel = (a.ergebnis.split(",") if a.ergebnis else None), a.titel or Path(a.datei).stem
    else:
        p.error("--beispiel oder --datei angeben")
    if a.ergebnis and a.beispiel:
        ergebnis = a.ergebnis.split(",")

    lc = a.lifecycle_werte.split(",") if (sp.lifecycle and a.lifecycle_werte) else None
    print("Rechne Faktenblatt …")
    fb = erstelle_faktenblatt(df, sp, titel, lc, ergebnis, a.minuten, a.stundensatz)
    print(f"{len(fb.fakten)} Fakten.")

    modell = Modell(a.anbieter, a.modell)
    print(f"Modell: {modell}")
    team = BeraterTeam(modell, a.runden, fortschritt=lambda t: print("  ·", t))
    e = team.starte(fb)
    md, js = speichern(e, a.ausgabe)
    print(f"\nBericht:   {md}\nProtokoll: {js}")
    print(f"Urteil der Kontrolle: {e.kontrolle.get('urteil')} · Befunde der Prüfung: {len(e.befunde)}")


if __name__ == "__main__":
    main()
