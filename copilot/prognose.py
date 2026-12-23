"""Prognose: Wie viele neue Fälle kommen in den nächsten Wochen – und wächst der Rückstand?

Bewusst einfache, erklärbare Methoden (keine Blackbox):
  1. „Durchschnitt“: Mittelwert der letzten 4 Wochen
  2. „Trend“:       Gerade durch die letzten bis zu 26 Wochen (lineare Regression)
Welche Methode genommen wird, entscheidet ein Rückblick-Test (Backtest): Beide Methoden „sagen“
die letzten Wochen vorher, als ob sie sie nicht kennen würden – die mit dem kleineren Fehler gewinnt.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def wochenreihe(log: pd.DataFrame, end_schritte: list[str]) -> pd.DataFrame:
    """Je Woche: neue Fälle (Start) und abgeschlossene Fälle (Ende mit End-Schritt). Letzte, unvollständige Woche fällt weg."""
    g = log.groupby("fall", sort=False)
    start = g["zeit"].min().dt.tz_localize(None) if g["zeit"].min().dt.tz is not None else g["zeit"].min()
    ende = g["zeit"].max().dt.tz_localize(None) if g["zeit"].max().dt.tz is not None else g["zeit"].max()
    fertig = g["schritt"].last().isin(end_schritte)
    neu = start.dt.to_period("W-SUN").value_counts()
    ab = ende[fertig].dt.to_period("W-SUN").value_counts()
    alle = pd.period_range(start.min().to_period("W-SUN"), max(start.max(), ende.max()).to_period("W-SUN"), freq="W-SUN")
    w = pd.DataFrame({"neu": neu, "abgeschlossen": ab}).reindex(alle, fill_value=0).fillna(0).astype(int)
    letzter_tag = max(start.max(), ende.max())
    if letzter_tag < w.index[-1].end_time.normalize():      # letzte Woche noch nicht vorbei
        w = w.iloc[:-1]
    w.index = w.index.start_time
    return w.rename_axis("woche").reset_index()


def _durchschnitt(werte: np.ndarray, h: int) -> np.ndarray:
    return np.repeat(werte[-4:].mean(), h)


def _trend(werte: np.ndarray, h: int) -> np.ndarray:
    y = werte[-26:]
    if len(y) < 4:
        return _durchschnitt(werte, h)
    x = np.arange(len(y))
    steigung, achse = np.polyfit(x, y, 1)
    return achse + steigung * np.arange(len(y), len(y) + h)


METHODEN = {"Durchschnitt": _durchschnitt, "Trend": _trend}


def backtest(werte: np.ndarray, test_wochen: int | None = None) -> dict:
    """Mittlerer Fehler je Methode, wenn man die letzten `test_wochen` Wochen hätte vorhersagen müssen."""
    test_wochen = test_wochen or max(2, min(6, len(werte) // 4))
    if len(werte) < test_wochen + 4:
        return {}
    train, test = werte[:-test_wochen], werte[-test_wochen:]
    return {name: float(np.mean(np.abs(f(train, test_wochen) - test))) for name, f in METHODEN.items()}


def vorhersage(reihe: pd.Series, wochen: int = 8, sicherheit: float = 0.8) -> dict:
    """Prognose für die nächsten `wochen` Wochen mit Spanne (80 % der Fälle sollten darin liegen)."""
    werte = reihe.to_numpy(dtype=float)
    if len(werte) < 3:
        raise ValueError("Für eine Prognose braucht man mindestens 3 vollständige Wochen.")
    fehler = backtest(werte)
    methode = min(fehler, key=fehler.get) if fehler else "Durchschnitt"
    punkt = np.clip(METHODEN[methode](werte, wochen), 0, None)
    # Spanne aus der Schwankung der letzten Wochen um den Mittelwert
    streuung = werte[-12:].std(ddof=1) if len(werte) >= 4 else werte.std()
    z = {0.8: 1.28, 0.9: 1.64, 0.95: 1.96}.get(sicherheit, 1.28)
    breite = z * streuung * np.sqrt(1 + np.arange(1, wochen + 1) / max(len(werte), 1))
    return {
        "methode": methode,
        "fehler_je_methode": {k: round(v, 1) for k, v in fehler.items()},
        "mittlerer_fehler": round(fehler.get(methode, float("nan")), 1) if fehler else None,
        "werte": punkt,
        "unten": np.clip(punkt - breite, 0, None),
        "oben": punkt + breite,
    }


def prognose_tabelle(w: pd.DataFrame, wochen: int = 8) -> tuple[pd.DataFrame, dict, dict]:
    """Neue und abgeschlossene Fälle vorhersagen. Gibt (Tabelle, Info neu, Info abgeschlossen) zurück."""
    neu = vorhersage(w["neu"], wochen)
    ab = vorhersage(w["abgeschlossen"], wochen)
    start = w["woche"].iloc[-1] + pd.Timedelta(weeks=1)
    t = pd.DataFrame({
        "woche": pd.date_range(start, periods=wochen, freq="7D"),
        "neu_erwartet": neu["werte"].round(1), "neu_unten": neu["unten"].round(1), "neu_oben": neu["oben"].round(1),
        "abgeschlossen_erwartet": ab["werte"].round(1),
    })
    t["rueckstand_veraenderung"] = (t["neu_erwartet"] - t["abgeschlossen_erwartet"]).cumsum().round(1)
    return t, neu, ab
