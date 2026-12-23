"""Analyse-Kern: funktioniert für jeden Event Log mit Fall, Schritt und Zeitstempel."""
from __future__ import annotations

import io
import os
import tempfile
from dataclasses import dataclass

import pandas as pd


@dataclass
class Spalten:
    """Welche Spalte im Datensatz welche Bedeutung hat."""
    fall: str
    schritt: str
    zeit: str
    ressource: str | None = None
    lifecycle: str | None = None


# ---------------------------------------------------------------- Laden

def lade_datei(quelle, dateiname: str) -> pd.DataFrame:
    """Liest CSV, Excel, Parquet oder XES (auch .xes.gz). quelle = Pfad oder Datei-Objekt."""
    name = dateiname.lower()
    if name.endswith(".csv"):
        return pd.read_csv(quelle, sep=None, engine="python")
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(quelle)
    if name.endswith(".parquet"):
        return pd.read_parquet(quelle)
    if name.endswith((".xes", ".xes.gz")):
        import pm4py
        if isinstance(quelle, (str, os.PathLike)):
            return pm4py.read_xes(str(quelle))
        endung = ".xes.gz" if name.endswith(".gz") else ".xes"
        with tempfile.NamedTemporaryFile(suffix=endung, delete=False) as tmp:
            tmp.write(quelle.read() if hasattr(quelle, "read") else quelle)
            pfad = tmp.name
        try:
            return pm4py.read_xes(pfad)
        finally:
            os.remove(pfad)
    raise ValueError(f"Dateiformat nicht unterstützt: {dateiname}")


def vorschlag_spalten(df: pd.DataFrame) -> dict:
    """Errät, welche Spalten Fall, Schritt und Zeit sein könnten."""
    spalten = list(df.columns)
    niedrig = {s: s.lower() for s in spalten}

    def finde(*muster):
        for m in muster:
            for s, sl in niedrig.items():
                if sl == m:
                    return s
        for m in muster:
            for s, sl in niedrig.items():
                if m in sl:
                    return s
        return None

    zeit = finde("time:timestamp", "timestamp", "zeitstempel", "zeit", "datum", "date", "time")
    if zeit is None:
        for s in spalten:
            if pd.api.types.is_datetime64_any_dtype(df[s]):
                zeit = s
                break
    return {
        "fall": finde("case:concept:name", "case_id", "caseid", "case", "fall", "fallnummer", "vorgang",
                     "auftrag", "antrag", "bestell", "ticket", "order", "nummer", "nr", "id"),
        "schritt": finde("concept:name", "activity", "aktivität", "aktivitaet", "schritt", "event"),
        "zeit": zeit,
        "ressource": finde("org:resource", "resource", "ressource", "mitarbeiter", "lehrkraft", "lehrer",
                           "bearbeiter", "sachbearbeiter", "tutor", "employee", "user"),
        "lifecycle": finde("lifecycle:transition", "lifecycle", "status"),
    }


def vorbereiten(df: pd.DataFrame, sp: Spalten, lifecycle_werte: list | None = None):
    """Bringt jeden Event Log in eine einheitliche Form: fall, schritt, zeit (+ ressource).

    Gibt (sauberer DataFrame, Info-Dict) zurück. Zeilen ohne Fall/Schritt/Zeit werden entfernt.
    """
    daten = df.copy()
    vorher = len(daten)
    if sp.lifecycle and lifecycle_werte:
        daten = daten[daten[sp.lifecycle].isin(lifecycle_werte)]
    nach_filter = len(daten)

    neu = pd.DataFrame({
        "fall": daten[sp.fall].astype(str),
        "schritt": daten[sp.schritt].astype(str),
        "zeit": pd.to_datetime(daten[sp.zeit], errors="coerce", utc=True),
    }, index=daten.index)
    if sp.ressource:
        neu["ressource"] = daten[sp.ressource].astype(str)

    unbrauchbar = neu["fall"].isin(["nan", "None", ""]) | neu["schritt"].isin(["nan", "None", ""]) | neu["zeit"].isna()
    neu = neu[~unbrauchbar]
    neu = neu.sort_values(["fall", "zeit"], kind="stable").reset_index(drop=True)
    info = {
        "zeilen_original": vorher,
        "durch_filter_entfernt": vorher - nach_filter,
        "unvollstaendig_entfernt": int(unbrauchbar.sum()),
        "zeilen_genutzt": len(neu),
    }
    return neu, info


# ---------------------------------------------------------------- Überblick

def steckbrief(log: pd.DataFrame) -> dict:
    """Kennzahlen des Datensatzes."""
    pro_fall = log.groupby("fall").size()
    return {
        "faelle": int(log["fall"].nunique()),
        "events": int(len(log)),
        "schritte": int(log["schritt"].nunique()),
        "ressourcen": int(log["ressource"].nunique()) if "ressource" in log else None,
        "von": log["zeit"].min(),
        "bis": log["zeit"].max(),
        "events_pro_fall_median": float(pro_fall.median()),
        "events_pro_fall_max": int(pro_fall.max()),
    }


def fehlende_werte(df: pd.DataFrame) -> pd.DataFrame:
    """Anteil fehlender Werte je Spalte des Originaldatensatzes."""
    anteil = df.isna().mean().mul(100).round(1)
    return (pd.DataFrame({"spalte": anteil.index, "fehlend_prozent": anteil.values})
            .sort_values("fehlend_prozent", ascending=False).reset_index(drop=True))


# ---------------------------------------------------------------- Fälle & Varianten

def fall_tabelle(log: pd.DataFrame) -> pd.DataFrame:
    """Eine Zeile je Fall: Start, Ende, Dauer, Anzahl Schritte, Variante, erster/letzter Schritt."""
    g = log.groupby("fall", sort=False)
    tab = pd.DataFrame({
        "start": g["zeit"].min(),
        "ende": g["zeit"].max(),
        "anzahl_events": g.size(),
        "variante": g["schritt"].agg(" → ".join),
        "erster_schritt": g["schritt"].first(),
        "letzter_schritt": g["schritt"].last(),
    })
    tab["dauer_tage"] = (tab["ende"] - tab["start"]).dt.total_seconds() / 86400
    return tab.reset_index()


def varianten(faelle: pd.DataFrame, top: int = 20) -> pd.DataFrame:
    """Häufigste Varianten (Abläufe) mit Anteil und mittlerer Dauer."""
    v = (faelle.groupby("variante")
         .agg(faelle=("fall", "size"), dauer_median_tage=("dauer_tage", "median"),
              anzahl_events=("anzahl_events", "first"))
         .sort_values("faelle", ascending=False).reset_index())
    v["anteil_prozent"] = (v["faelle"] / v["faelle"].sum() * 100).round(2)
    v["anteil_kumuliert"] = v["anteil_prozent"].cumsum().round(2)
    v.insert(0, "rang", range(1, len(v) + 1))
    return v.head(top)


# ---------------------------------------------------------------- Übergänge, Engpässe

def kanten(log: pd.DataFrame) -> pd.DataFrame:
    """Alle direkten Übergänge A → B mit Häufigkeit und Wartezeit (in Stunden)."""
    nach = log.groupby("fall", sort=False)["schritt"].shift(-1)
    zeit_nach = log.groupby("fall", sort=False)["zeit"].shift(-1)
    paare = pd.DataFrame({
        "von": log["schritt"], "nach": nach,
        "warte_h": (zeit_nach - log["zeit"]).dt.total_seconds() / 3600,
        "fall": log["fall"],
    }).dropna(subset=["nach"])
    k = (paare.groupby(["von", "nach"])
         .agg(anzahl=("fall", "size"), faelle=("fall", "nunique"),
              warte_median_h=("warte_h", "median"), warte_mittel_h=("warte_h", "mean"),
              warte_summe_h=("warte_h", "sum"))
         .reset_index())
    return k.sort_values("anzahl", ascending=False).reset_index(drop=True)


def engpaesse(k: pd.DataFrame, top: int = 10, min_anzahl: int = 20) -> pd.DataFrame:
    """Übergänge, bei denen insgesamt am meisten Zeit verloren geht (Häufigkeit × Wartezeit)."""
    e = k[k["anzahl"] >= min_anzahl].copy()
    e["warte_summe_tage"] = e["warte_summe_h"] / 24
    return e.sort_values("warte_summe_h", ascending=False).head(top).reset_index(drop=True)


# ---------------------------------------------------------------- Schleifen & Kosten

def schleifen(log: pd.DataFrame) -> pd.DataFrame:
    """Schritte, die im selben Fall mehrfach vorkommen (Nacharbeit)."""
    je = log.groupby(["fall", "schritt"]).size().rename("n").reset_index()
    alle_faelle = log["fall"].nunique()
    s = (je.groupby("schritt")
         .agg(faelle_mit_schritt=("fall", "size"),
              faelle_mit_wiederholung=("n", lambda x: int((x > 1).sum())),
              zusaetzliche_ausfuehrungen=("n", lambda x: int((x - 1).clip(lower=0).sum())))
         .reset_index())
    s["anteil_faelle_prozent"] = (s["faelle_mit_wiederholung"] / alle_faelle * 100).round(1)
    s = s[s["faelle_mit_wiederholung"] > 0]
    return s.sort_values("zusaetzliche_ausfuehrungen", ascending=False).reset_index(drop=True)


def kosten_schleifen(s: pd.DataFrame, minuten_pro_ausfuehrung: float,
                     stundensatz_eur: float, jahre_im_datensatz: float = 1.0) -> pd.DataFrame:
    """Rechnet zusätzliche Ausführungen in Arbeitsstunden und Euro pro Jahr um."""
    k = s.copy()
    k["stunden"] = k["zusaetzliche_ausfuehrungen"] * minuten_pro_ausfuehrung / 60
    k["kosten_eur"] = k["stunden"] * stundensatz_eur
    faktor = 1 / jahre_im_datensatz if jahre_im_datensatz > 0 else 1
    k["kosten_eur_pro_jahr"] = (k["kosten_eur"] * faktor).round(0)
    return k


# ---------------------------------------------------------------- Mitarbeiter

def schritt_je_ressource(log: pd.DataFrame, schritt: str, min_faelle: int = 5) -> pd.DataFrame:
    """Wie oft kommt ein bestimmter Schritt in den Fällen jedes Mitarbeiters vor?

    Ein Fall zählt für jeden Mitarbeiter, der darin vorkommt.
    """
    if "ressource" not in log:
        return pd.DataFrame()
    mit = set(log.loc[log["schritt"] == schritt, "fall"])  # fälle in denen der schritt vorkommt
    je = log[["ressource", "fall"]].drop_duplicates()
    je = je.assign(mit_schritt=je["fall"].isin(mit))
    r = je.groupby("ressource")["mit_schritt"].agg(faelle="size", mit_schritt="sum").reset_index()
    r = r[r["faelle"] >= min_faelle]
    r["anteil_prozent"] = (r["mit_schritt"] / r["faelle"] * 100).round(1)
    return r.sort_values("anteil_prozent", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- Prozesslandkarte

def _de(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def _dauer_text(stunden: float) -> str:
    if pd.isna(stunden):
        return "–"
    if stunden < 1:
        return f"{stunden * 60:.0f} min"
    if stunden < 48:
        return f"{stunden:.1f} h".replace(".", ",")
    return f"{stunden / 24:.1f} Tage".replace(".", ",")


def prozesslandkarte_dot(log: pd.DataFrame, k: pd.DataFrame, max_kanten: int = 30,
                         metrik: str = "anzahl") -> str:
    """Erzeugt die Prozesslandkarte als Graphviz-DOT-Text (wird im Browser gezeichnet).

    metrik = "anzahl" (wie oft) oder "warte_median_h" (wie lange gewartet wird).
    """
    sichtbar = k.sort_values("anzahl", ascending=False).head(max_kanten)
    knoten_n = log["schritt"].value_counts()
    knoten = set(sichtbar["von"]) | set(sichtbar["nach"])

    faelle = log.groupby("fall", sort=False)["schritt"]
    starts = faelle.first().value_counts()
    enden = faelle.last().value_counts()

    max_n = max(sichtbar["anzahl"].max(), 1)
    zeilen = ['digraph G {', 'rankdir=TB;', 'bgcolor="transparent";',
              'node [shape=box, style="rounded,filled", fillcolor="#e8f1fc", color="#257de0", '
              'fontname="Helvetica", fontsize=11];',
              'edge [fontname="Helvetica", fontsize=9, color="#666666"];',
              '"__start" [label="Start", shape=circle, fillcolor="#257de0", fontcolor="white", width=0.6];',
              '"__ende" [label="Ende", shape=doublecircle, fillcolor="#191919", fontcolor="white", width=0.5];']

    def q(t):
        return '"' + str(t).replace('"', "'") + '"'

    for n in knoten:
        name = str(n).replace('"', "'")
        zeilen.append(f'{q(n)} [label="{name}\\n({_de(knoten_n.get(n, 0))})"];')
    for _, r in sichtbar.iterrows():
        breite = 0.6 + 4 * r["anzahl"] / max_n
        label = _de(r["anzahl"]) if metrik == "anzahl" else _dauer_text(r["warte_median_h"])
        zeilen.append(f'{q(r["von"])} -> {q(r["nach"])} [label="{label}", penwidth={breite:.2f}];')
    for n, c in starts.items():
        if n in knoten:
            zeilen.append(f'"__start" -> {q(n)} [label="{_de(c)}", style=dashed];')
    for n, c in enden.items():
        if n in knoten:
            zeilen.append(f'{q(n)} -> "__ende" [label="{_de(c)}", style=dashed];')
    zeilen.append("}")
    return "\n".join(zeilen)
