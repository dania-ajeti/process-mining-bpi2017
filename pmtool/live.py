"""Live-Überwachung: offene Fälle erkennen und vor zu langen Wartezeiten warnen."""
from __future__ import annotations

import pandas as pd


def end_schritte_vorschlag(log: pd.DataFrame, min_anteil: float = 0.03, ruhe_tage: float = 30) -> list[str]:
    """Schlägt Schritte vor, mit denen Fälle typischerweise enden (z. B. 'Abgeschlossen').

    Betrachtet nur Fälle, bei denen seit `ruhe_tage` nichts mehr passiert ist – die sind sehr
    wahrscheinlich wirklich fertig.
    """
    g = log.groupby("fall", sort=False)
    ruhig = g["zeit"].max() < log["zeit"].max() - pd.Timedelta(days=ruhe_tage)
    letzte = g["schritt"].last()
    if ruhig.sum() >= 50:
        letzte = letzte[ruhig]
    anteile = letzte.value_counts(normalize=True)
    vorschlag = list(anteile[anteile >= min_anteil].index)
    # Schritte, deren Name nach Ende klingt, kommen dazu (wenn sie als letzter Schritt vorkommen)
    woerter = ("cancel", "storn", "denied", "declin", "refus", "reject", "ablehn", "abgelehnt",
               "abgeschlossen", "closed", "erledigt", "beendet", "abgebrochen")
    for s in anteile.index:
        if s not in vorschlag and any(w in s.lower() for w in woerter):
            vorschlag.append(s)
    return vorschlag


def fall_status(log: pd.DataFrame, end_schritte: list[str], jetzt: pd.Timestamp) -> pd.DataFrame:
    """Eine Zeile je Fall mit Status offen/abgeschlossen und Alter."""
    g = log.groupby("fall", sort=False)
    st = pd.DataFrame({
        "start": g["zeit"].min(),
        "letzte_aktivitaet": g["zeit"].max(),
        "letzter_schritt": g["schritt"].last(),
        "anzahl_events": g.size(),
    })
    if "ressource" in log:
        st["letzte_ressource"] = g["ressource"].last()
    st["offen"] = ~st["letzter_schritt"].isin(end_schritte)
    st["alter_tage"] = (jetzt - st["start"]).dt.total_seconds() / 86400
    st["wartet_seit_h"] = (jetzt - st["letzte_aktivitaet"]).dt.total_seconds() / 3600
    return st.reset_index()


def wartezeit_profil(log: pd.DataFrame, quantil: float = 0.9, min_anzahl: int = 20) -> pd.DataFrame:
    """Lernt aus der Vergangenheit: Wie lange dauert es nach Schritt X üblicherweise bis zum nächsten Schritt?

    Ergebnis je Schritt: Median und Quantil (z. B. 90 %) der Wartezeit in Stunden.
    """
    zeit_nach = log.groupby("fall", sort=False)["zeit"].shift(-1)
    warte = pd.DataFrame({"schritt": log["schritt"],
                          "warte_h": (zeit_nach - log["zeit"]).dt.total_seconds() / 3600}).dropna()
    p = (warte.groupby("schritt")["warte_h"]
         .agg(anzahl="size", median_h="median", grenze_h=lambda x: x.quantile(quantil))
         .reset_index())
    return p[p["anzahl"] >= min_anzahl].reset_index(drop=True)


def warnungen(status: pd.DataFrame, profil: pd.DataFrame, faktor: float = 1.0,
              feste_grenze_h: float | None = None, min_grenze_h: float = 24) -> pd.DataFrame:
    """Offene Fälle, die länger warten als üblich.

    Grenze = Erfahrungswert (Quantil) × faktor, mindestens `min_grenze_h` Stunden –
    oder eine feste Grenze in Stunden.
    """
    offen = status[status["offen"]].merge(profil[["schritt", "median_h", "grenze_h"]],
                                          left_on="letzter_schritt", right_on="schritt", how="left")
    if feste_grenze_h is not None:
        offen["grenze_h"] = feste_grenze_h
    else:
        offen["grenze_h"] = (offen["grenze_h"] * faktor).clip(lower=min_grenze_h)
    w = offen[offen["grenze_h"].notna() & (offen["wartet_seit_h"] > offen["grenze_h"])].copy()
    w["ueberschreitung"] = w["wartet_seit_h"] / w["grenze_h"]
    w["stufe"] = pd.cut(w["ueberschreitung"], [1, 2, float("inf")], labels=["Achtung", "Kritisch"],
                        include_lowest=True)
    return w.drop(columns=["schritt"]).sort_values("ueberschreitung", ascending=False).reset_index(drop=True)


def verlauf(log: pd.DataFrame, end_schritte: list[str], frequenz: str = "W") -> pd.DataFrame:
    """Neue und abgeschlossene Fälle je Woche (oder Tag/Monat)."""
    g = log.groupby("fall", sort=False)
    start = g["zeit"].min().dt.tz_localize(None) if g["zeit"].min().dt.tz is not None else g["zeit"].min()
    ende_zeit = g["zeit"].max()
    ende_zeit = ende_zeit.dt.tz_localize(None) if ende_zeit.dt.tz is not None else ende_zeit
    fertig = g["schritt"].last().isin(end_schritte)
    neu = start.dt.to_period(frequenz).value_counts().rename("neu")
    ab = ende_zeit[fertig].dt.to_period(frequenz).value_counts().rename("abgeschlossen")
    v = pd.concat([neu, ab], axis=1).fillna(0).sort_index()
    v.index = v.index.to_timestamp()
    return v.rename_axis("zeitraum").reset_index()
