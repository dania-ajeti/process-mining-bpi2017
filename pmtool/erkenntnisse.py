"""Tiefere Erkenntnisse: Ergebnis je Fall, feste Fristen, doppelt protokollierte Schritte, Fall-Merkmale.

Diese Funktionen verhindern typische Fehlinterpretationen – z. B. eine automatische
30-Tage-Frist als „langsame Mitarbeiter“ zu deuten oder zwei gleichzeitig protokollierte
Schritte als Nacharbeit zu zählen.
"""
from __future__ import annotations

import pandas as pd


def fall_ergebnis(log: pd.DataFrame, ergebnis_schritte: list[str]) -> pd.Series:
    """Ergebnis je Fall: der erste der `ergebnis_schritte`, der im Fall vorkommt (Reihenfolge = Priorität).

    Fälle ohne einen dieser Schritte bekommen "offen / ohne Ergebnis".
    """
    treffer = log[log["schritt"].isin(ergebnis_schritte)]
    rang = {s: i for i, s in enumerate(ergebnis_schritte)}
    treffer = treffer.assign(_rang=treffer["schritt"].map(rang))
    erstes = treffer.sort_values("_rang").groupby("fall")["schritt"].first()
    alle = pd.Series(log["fall"].unique(), name="fall")
    return alle.map(erstes).fillna("offen / ohne Ergebnis").set_axis(alle).rename("ergebnis")


def ergebnis_tabelle(faelle: pd.DataFrame, ergebnis: pd.Series) -> pd.DataFrame:
    """Anzahl, Anteil und Durchlaufzeit je Ergebnis."""
    f = faelle.assign(ergebnis=faelle["fall"].map(ergebnis))
    t = (f.groupby("ergebnis")["dauer_tage"]
         .agg(faelle="size", dauer_median_tage="median").reset_index()
         .sort_values("faelle", ascending=False))
    t["anteil_prozent"] = (t["faelle"] / t["faelle"].sum() * 100).round(1)
    return t.reset_index(drop=True)


def uebergaenge_detail(log: pd.DataFrame) -> pd.DataFrame:
    """Alle Übergänge A → B einzeln (eine Zeile je Übergang) mit Wartezeit und Ressource des Folgeschritts."""
    g = log.groupby("fall", sort=False)
    d = pd.DataFrame({
        "fall": log["fall"],
        "von": log["schritt"],
        "nach": g["schritt"].shift(-1),
        "warte_h": (g["zeit"].shift(-1) - log["zeit"]).dt.total_seconds() / 3600,
    })
    if "ressource" in log:
        d["ressource_nach"] = g["ressource"].shift(-1)
    return d.dropna(subset=["nach"])


def fristen(log: pd.DataFrame, min_anzahl: int = 50, toleranz: float = 0.05,
            min_anteil: float = 0.6, min_stunden: float = 24) -> pd.DataFrame:
    """Findet Übergänge, deren Wartezeit fast immer gleich lang ist – typisch für feste Fristen oder Automatik.

    Beispiel: 86 % der Fälle werden genau ~30,7 Tage nach „A_Complete“ storniert → automatische Frist,
    kein langsamer Mitarbeiter.
    """
    d = uebergaenge_detail(log)
    zeilen = []
    for (von, nach), grp in d.groupby(["von", "nach"]):
        if len(grp) < min_anzahl:
            continue
        median = grp["warte_h"].median()
        if median < min_stunden:
            continue
        nah = grp["warte_h"].between(median * (1 - toleranz), median * (1 + toleranz))
        anteil = nah.mean()
        if anteil < min_anteil:
            continue
        zeile = {"von": von, "nach": nach, "anzahl": len(grp), "frist_tage": round(median / 24, 1),
                 "anteil_an_frist_prozent": round(anteil * 100, 1)}
        if "ressource_nach" in grp:
            top = grp["ressource_nach"].value_counts(normalize=True)
            zeile["haupt_ressource"] = top.index[0]
            zeile["haupt_ressource_prozent"] = round(top.iloc[0] * 100, 1)
        zeilen.append(zeile)
    spalten = ["von", "nach", "anzahl", "frist_tage", "anteil_an_frist_prozent",
               "haupt_ressource", "haupt_ressource_prozent"]
    return pd.DataFrame(zeilen, columns=spalten).sort_values("anzahl", ascending=False).reset_index(drop=True)


def gleichzeitige_schritte(log: pd.DataFrame, min_anteil: float = 0.95, max_sekunden: float = 60,
                           min_anzahl: int = 20) -> pd.DataFrame:
    """Schrittpaare, die fast immer direkt nacheinander in derselben Sekunde/Minute protokolliert werden.

    Beispiel: „O_Create Offer“ → „O_Created“. Das ist ein Vorgang, nicht zwei – darf bei Schleifen
    und Kosten nicht doppelt gezählt werden.
    """
    d = uebergaenge_detail(log)
    je_von = log["schritt"].value_counts()
    k = (d.assign(schnell=d["warte_h"] * 3600 <= max_sekunden)
         .groupby(["von", "nach"])
         .agg(anzahl=("fall", "size"), schnell=("schnell", "mean")).reset_index())
    k["anteil_von"] = k["anzahl"] / k["von"].map(je_von)
    k = k[(k["anzahl"] >= min_anzahl) & (k["schnell"] >= min_anteil) & (k["anteil_von"] >= min_anteil)]
    k["anteil_prozent"] = (k["anteil_von"] * 100).round(1)
    return k[["von", "nach", "anzahl", "anteil_prozent"]].sort_values("anzahl", ascending=False).reset_index(drop=True)


def fall_merkmale(df: pd.DataFrame, fall_spalte: str, ausschliessen: list[str] | None = None,
                  max_kategorien: int = 15) -> pd.DataFrame:
    """Sucht Spalten, die je Fall nur einen Wert haben (z. B. Kreditzweck, Kundentyp, Betrag).

    Zahlen werden in 4 gleich große Gruppen (Quartile) eingeteilt. Ergebnis: eine Zeile je Fall.
    """
    ausschliessen = set(ausschliessen or []) | {fall_spalte}
    g = df.groupby(df[fall_spalte].astype(str), sort=False)
    ergebnis = {}
    for spalte in df.columns:
        if spalte in ausschliessen:
            continue
        je_fall = g[spalte].nunique(dropna=True)
        if (je_fall <= 1).mean() < 0.99 or df[spalte].isna().mean() > 0.5:
            continue
        werte = g[spalte].first()
        if pd.api.types.is_numeric_dtype(werte) and werte.nunique() > max_kategorien:
            try:
                werte = pd.qcut(werte, 4, duplicates="drop").astype(str)
            except ValueError:
                continue
        elif werte.nunique() < 2 or werte.nunique() > max_kategorien:
            continue
        ergebnis[spalte] = werte.astype(str)
    return pd.DataFrame(ergebnis).rename_axis("fall").reset_index()


def merkmal_vergleich(faelle: pd.DataFrame, merkmale: pd.DataFrame,
                      ergebnis: pd.Series | None = None, min_faelle: int = 30) -> pd.DataFrame:
    """Vergleicht Durchlaufzeit (und Ergebnis-Anteile) zwischen den Gruppen jedes Merkmals.

    `spreizung_tage` = Unterschied zwischen schnellster und langsamster Gruppe – je größer,
    desto eher hängt das Merkmal mit langen Fällen zusammen (Hinweis, kein Beweis).
    """
    f = faelle[["fall", "dauer_tage"]].merge(merkmale, on="fall", how="inner")
    if ergebnis is not None:
        f["ergebnis"] = f["fall"].map(ergebnis)
    zeilen = []
    for spalte in merkmale.columns.drop("fall"):
        grp = f.groupby(spalte)
        t = grp["dauer_tage"].agg(faelle="size", dauer_median_tage="median")
        if ergebnis is not None:
            anteile = pd.crosstab(f[spalte], f["ergebnis"], normalize="index").mul(100).round(1)
            t = t.join(anteile.add_prefix("ergebnis_"))
        t = t[t["faelle"] >= min_faelle]
        if len(t) < 2:
            continue
        for wert, r in t.iterrows():
            zeilen.append({"merkmal": spalte, "wert": wert, **r.to_dict(),
                           "spreizung_tage": round(t["dauer_median_tage"].max() - t["dauer_median_tage"].min(), 1)})
    return pd.DataFrame(zeilen)
