"""Faktenblatt: alle Zahlen, mit denen die Agenten arbeiten dürfen – berechnet von Python, nicht von der KI.

Jeder Fakt hat eine ID (F01, F02 …). Die Agenten müssen sich auf diese IDs beziehen,
so kann man jede Aussage im Bericht bis zur Rechnung zurückverfolgen.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from pmtool import (Spalten, vorbereiten, steckbrief, fall_tabelle, varianten, kanten, engpaesse, schleifen,
                    schritt_je_ressource)
from pmtool.erkenntnisse import (fall_ergebnis, ergebnis_tabelle, fristen, gleichzeitige_schritte,
                                 fall_merkmale, merkmal_vergleich)


def de(x, nachkomma: int = 0) -> str:
    """Deutsche Zahl: 1.234,5"""
    text = f"{x:,.{nachkomma}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class Fakt:
    id: str
    kategorie: str
    text: str
    werte: dict = field(default_factory=dict)
    hebel: dict | None = None   # z. B. {"art": "arbeitsstunden", "pro_jahr": 2824.0}

    def zeile(self) -> str:
        h = ""
        if self.hebel:
            einheit = "Arbeitsstunden/Jahr" if self.hebel["art"] == "arbeitsstunden" else "Wartetage/Jahr (Summe aller Fälle)"
            h = f" [HEBEL: {de(self.hebel['pro_jahr'])} {einheit}]"
        return f"{self.id} [{self.kategorie}] {self.text}{h}"


@dataclass
class Faktenblatt:
    titel: str
    fakten: list[Fakt]
    annahmen: dict

    def text(self) -> str:
        kopf = (f"FAKTENBLATT: {self.titel}\n"
                f"Annahmen für Kosten: {de(self.annahmen['minuten_pro_ausfuehrung'])} Minuten pro Ausführung, "
                f"{de(self.annahmen['stundensatz_eur'])} € pro Stunde, Zeitraum {de(self.annahmen['jahre'], 2)} Jahre.\n")
        return kopf + "\n".join(f.zeile() for f in self.fakten)

    def nach_id(self) -> dict[str, Fakt]:
        return {f.id: f for f in self.fakten}

    def als_dict(self) -> dict:
        return {"titel": self.titel, "annahmen": self.annahmen,
                "fakten": [vars(f) for f in self.fakten]}


def _dauer(stunden: float) -> str:
    if stunden < 1:
        return f"{de(stunden * 60)} Minuten"
    if stunden < 48:
        return f"{de(stunden, 1)} Stunden"
    return f"{de(stunden / 24, 1)} Tage"


def erstelle_faktenblatt(df: pd.DataFrame, sp: Spalten, titel: str = "Prozessanalyse",
                         lifecycle_werte: list[str] | None = None,
                         ergebnis_schritte: list[str] | None = None,
                         minuten_pro_ausfuehrung: float = 10, stundensatz_eur: float = 45,
                         top: int = 5) -> Faktenblatt:
    """Rechnet alle Kennzahlen aus und packt sie in ein kompaktes Faktenblatt (auch für kleine lokale Modelle)."""
    log, info = vorbereiten(df, sp, lifecycle_werte)
    sb = steckbrief(log)
    faelle = fall_tabelle(log)
    jahre = max((sb["bis"] - sb["von"]).days / 365, 1 / 365)
    fakten: list[Fakt] = []

    def neu(kategorie, text, werte=None, hebel=None):
        fakten.append(Fakt(f"F{len(fakten) + 1:02d}", kategorie, text, werte or {}, hebel))

    # --- Überblick
    d = faelle["dauer_tage"]
    neu("Überblick", f"{de(sb['faelle'])} Fälle, {de(sb['events'])} Ereignisse, {de(sb['schritte'])} verschiedene Schritte, "
                     f"Zeitraum {sb['von']:%d.%m.%Y} bis {sb['bis']:%d.%m.%Y}.",
        {"faelle": sb["faelle"], "events": sb["events"], "schritte": sb["schritte"]})
    neu("Durchlaufzeit", f"Ein Fall dauert im Median {de(d.median(), 1)} Tage, im Durchschnitt {de(d.mean(), 1)} Tage; "
                         f"90 % sind nach {de(d.quantile(0.9), 1)} Tagen fertig.",
        {"median_tage": round(d.median(), 1), "mittel_tage": round(d.mean(), 1), "p90_tage": round(d.quantile(0.9), 1)})

    v = varianten(faelle, 10)
    neu("Varianten", f"Es gibt {de(faelle['variante'].nunique())} verschiedene Abläufe (Varianten). Die häufigste deckt "
                     f"{de(v['anteil_prozent'].iloc[0], 1)} % der Fälle ab, die 10 häufigsten zusammen {de(v['anteil_prozent'].sum(), 1)} %.",
        {"varianten": int(faelle["variante"].nunique()), "top1_prozent": float(v["anteil_prozent"].iloc[0]),
         "top10_prozent": round(float(v["anteil_prozent"].sum()), 1)})

    # --- Ergebnisse
    ergebnis = None
    if ergebnis_schritte:
        ergebnis = fall_ergebnis(log, ergebnis_schritte)
        for _, r in ergebnis_tabelle(faelle, ergebnis).iterrows():
            if r["anteil_prozent"] < 1:
                continue
            neu("Ergebnis", f"Ergebnis „{r['ergebnis']}“: {de(r['faelle'])} Fälle ({de(r['anteil_prozent'], 1)} %), "
                            f"Durchlaufzeit im Median {de(r['dauer_median_tage'], 1)} Tage.",
                {"faelle": int(r["faelle"]), "anteil_prozent": float(r["anteil_prozent"]),
                 "median_tage": round(float(r["dauer_median_tage"]), 1)})

    # --- Engpässe (+ Fristen erkennen)
    fr = fristen(log, min_anzahl=20)
    frist_map = {(r["von"], r["nach"]): r for _, r in fr.iterrows()}
    k = kanten(log)
    for _, r in engpaesse(k, top).iterrows():
        pro_jahr = r["warte_summe_h"] / 24 / jahre
        text = (f"Engpass „{r['von']} → {r['nach']}“: {de(r['anzahl'])}-mal, Wartezeit im Median {_dauer(r['warte_median_h'])}, "
                f"zusammen {de(pro_jahr)} Wartetage pro Jahr.")
        f = frist_map.get((r["von"], r["nach"]))
        if f is not None:
            text += (f" HINWEIS: {de(f['anteil_an_frist_prozent'], 1)} % dieser Wartezeiten liegen bei ca. {de(f['frist_tage'], 1)} Tagen "
                     f"→ vermutlich eine feste Frist oder Automatik, kein langsames Arbeiten")
            if isinstance(f.get("haupt_ressource"), str) and f.get("haupt_ressource_prozent", 0) >= 80:
                text += f"; der Folgeschritt wird zu {de(f['haupt_ressource_prozent'], 1)} % von „{f['haupt_ressource']}“ ausgeführt (evtl. Systemnutzer)"
            text += "."
        neu("Engpass", text, {"anzahl": int(r["anzahl"]), "warte_median_h": round(float(r["warte_median_h"]), 1),
                              "wartetage_pro_jahr": round(pro_jahr)},
            {"art": "wartetage", "pro_jahr": round(pro_jahr)})

    # --- Schleifen (doppelt protokollierte Schritte nicht doppelt zählen)
    gl = gleichzeitige_schritte(log)
    doppelt = set(gl["nach"])   # zweiter Schritt eines Paars = selber Vorgang
    for _, r in gl.head(3).iterrows():
        neu("Datenhinweis", f"„{r['von']}“ und „{r['nach']}“ werden zu {de(r['anteil_prozent'], 1)} % direkt nacheinander "
                            f"(unter 1 Minute) protokolliert → gleicher Vorgang oder Automatik, nicht doppelt zählen.")
    s = schleifen(log)
    s = s[~s["schritt"].isin(doppelt)].head(top)
    for _, r in s.iterrows():
        stunden = r["zusaetzliche_ausfuehrungen"] * minuten_pro_ausfuehrung / 60 / jahre
        neu("Wiederholung", f"„{r['schritt']}“ wird in {de(r['faelle_mit_wiederholung'])} Fällen ({de(r['anteil_faelle_prozent'], 1)} %) "
                            f"mehrfach ausgeführt, {de(r['zusaetzliche_ausfuehrungen'] / jahre)} zusätzliche Ausführungen pro Jahr "
                            f"≈ {de(stunden)} Arbeitsstunden pro Jahr (Annahme). Prüfen: gewollt oder Nacharbeit?",
            {"faelle": int(r["faelle_mit_wiederholung"]), "anteil_prozent": float(r["anteil_faelle_prozent"]),
             "stunden_pro_jahr": round(stunden)},
            {"art": "arbeitsstunden", "pro_jahr": round(stunden)})

    # --- Sonderschritte: seltene Schritte (Korrekturen, Nachträge, Prüfungen) und wer betroffen ist
    anteil_faelle = log.groupby("schritt")["fall"].nunique() / sb["faelle"]
    ausnahme = set(ergebnis_schritte or []) | doppelt
    sonder = anteil_faelle[(anteil_faelle >= 0.02) & (anteil_faelle <= 0.35) & ~anteil_faelle.index.isin(ausnahme)]
    for schritt in log[log["schritt"].isin(sonder.index)]["schritt"].value_counts().head(3).index:
        anzahl = int((log["schritt"] == schritt).sum())
        stunden = anzahl * minuten_pro_ausfuehrung / 60 / jahre
        text = (f"Sonderschritt „{schritt}“ kommt in {de(sonder[schritt] * 100, 1)} % der Fälle vor "
                f"({de(anzahl / jahre)}-mal pro Jahr ≈ {de(stunden)} Arbeitsstunden pro Jahr, falls manuell; Annahme).")
        if "ressource" in log:
            r = schritt_je_ressource(log, schritt, min_faelle=max(20, int(sb["faelle"] * 0.02)))
            fall_anteil = log.groupby("ressource")["fall"].nunique() / sb["faelle"]
            r = r[r["ressource"].map(fall_anteil) <= 0.5]          # Systeme/Büro, die überall vorkommen, nicht vergleichen
            schnitt = sonder[schritt] * 100
            auffaellig = r[r["anteil_prozent"] >= max(1.8 * schnitt, schnitt + 5)].head(3)
            if not auffaellig.empty:
                text += (" Deutlich häufiger in Fällen von " + ", ".join(
                    f"„{x['ressource']}“ ({de(x['anteil_prozent'], 1)} % von {de(x['faelle'])} Fällen)" for _, x in auffaellig.iterrows())
                    + " – Hinweis auf Ursache (Schulung, Technik, Arbeitsweise), keine Bewertung von Personen.")
        neu("Sonderschritt", text, {"anteil_prozent": round(float(sonder[schritt] * 100), 1),
                                    "stunden_pro_jahr": round(stunden)},
            {"art": "arbeitsstunden", "pro_jahr": round(stunden)})

    # --- Ressourcen
    if "ressource" in log:
        anteil = log["ressource"].value_counts(normalize=True)
        neu("Ressourcen", f"{de(log['ressource'].nunique())} Mitarbeiter/Systeme. „{anteil.index[0]}“ führt "
                          f"{de(anteil.iloc[0] * 100, 1)} % aller Ereignisse aus.",
            {"ressourcen": int(log["ressource"].nunique()), "top_prozent": round(float(anteil.iloc[0] * 100), 1)})

    # --- Fall-Merkmale (Hinweise auf Ursachen)
    weg = [c for c in [sp.schritt, sp.zeit, sp.ressource, sp.lifecycle] if c]
    merkmale = fall_merkmale(df, sp.fall, ausschliessen=weg)
    if len(merkmale.columns) > 1:
        vg = merkmal_vergleich(faelle, merkmale, ergebnis, min_faelle=min(30, max(5, sb["faelle"] // 20)))
        if not vg.empty:
            for name, grp in sorted(vg.groupby("merkmal"), key=lambda x: -x[1]["spreizung_tage"].iloc[0])[:3]:
                grp = grp.sort_values("dauer_median_tage")
                teile = []
                for _, r in grp.head(8).iterrows():
                    t = f"{r['wert']}: {de(r['faelle'])} Fälle, {de(r['dauer_median_tage'], 1)} Tage"
                    if ergebnis_schritte:
                        neg = [c for c in grp.columns if c.startswith("ergebnis_") and c != "ergebnis_offen / ohne Ergebnis"]
                        t += " (" + ", ".join(f"{c[9:]} {de(r[c], 1)} %" for c in neg) + ")"
                    teile.append(t)
                neu("Merkmal", f"Nach „{name}“ (Median-Durchlaufzeit, Ergebnis-Anteile): " + "; ".join(teile) + ".",
                    {"merkmal": name, "spreizung_tage": float(grp["spreizung_tage"].iloc[0])})

    return Faktenblatt(titel, fakten, {"minuten_pro_ausfuehrung": minuten_pro_ausfuehrung,
                                       "stundensatz_eur": stundensatz_eur, "jahre": round(jahre, 2),
                                       "datenqualitaet": info})
