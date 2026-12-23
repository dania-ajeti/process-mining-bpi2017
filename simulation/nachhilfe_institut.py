"""Beispielfirma „LernWerk Nachhilfe“ (erfunden): simulierte Datenbank einer Nachhilfe-App.

So sieht es in echten Firmen aus: Die Daten liegen NICHT als fertiger Event Log vor, sondern verteilt
auf mehrere Tabellen (Termine, Check-ins, Stunden, Abrechnungen). Der Prozess-Copilot holt sie mit
einer SQL-Abfrage (SQL_EVENTLOG unten) zusammen – genau so würdest du es bei einer echten Firma machen.

Eingebaute Probleme (die das Tool finden soll):
  - Zwei Lehrkräfte vergessen oft den Check-out → Büro muss nachtragen und Stunden korrigieren
  - Abrechnung nur einmal im Monat → spät bestätigte Stunden rutschen in den Folgemonat (Gehalt kommt später)
  - Kurzfristig gebuchte Termine haben mehr „Nicht erschienen“

Benutzung:
    .venv/bin/python -m simulation.nachhilfe_institut              # Datenbank bis heute erzeugen
    .venv/bin/python -m simulation.nachhilfe_institut --bis 2026-12-18
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ORDNER = Path(__file__).resolve().parent.parent
DB = ORDNER / "data" / "beispiele" / "lernwerk_app.db"

FAECHER = ["Mathe", "Mathe", "Mathe", "Englisch", "Deutsch", "Physik", "Chemie", "Wirtschaft"]
LEHRKRAEFTE = {  # Name: Wahrscheinlichkeit, den Check-out zu vergessen
    "Frau Becker": 0.04, "Herr Yilmaz": 0.05, "Frau Schulz": 0.32, "Herr Wagner": 0.06,
    "Frau Kaya": 0.05, "Herr Hoffmann": 0.28, "Frau Neumann": 0.03, "Herr Berisha": 0.05,
}
FERIEN = [("2026-03-30", "2026-04-10"), ("2026-06-29", "2026-08-07"),
          ("2026-10-05", "2026-10-16"), ("2026-12-21", "2027-01-08")]   # vereinfacht

SQL_EVENTLOG = """
-- Event Log aus den Tabellen der Nachhilfe-App: jede Zeitspalte wird zu einem Schritt
SELECT t.id AS fall, 'Termin gebucht' AS schritt, t.gebucht_am AS zeit, 'Sekretariat' AS ressource,
       t.fach, t.klassenstufe, t.vorlauf_tage
FROM termine t
UNION ALL
SELECT e.termin_id, 'Erinnerung gesendet', e.gesendet_am, 'System', t.fach, t.klassenstufe, t.vorlauf_tage
FROM erinnerungen e JOIN termine t ON t.id = e.termin_id
UNION ALL
SELECT t.id, 'Termin abgesagt', t.abgesagt_am, 'Sekretariat', t.fach, t.klassenstufe, t.vorlauf_tage
FROM termine t WHERE t.abgesagt_am IS NOT NULL
UNION ALL
SELECT t.id, 'Nicht erschienen', t.beginn, l.name, t.fach, t.klassenstufe, t.vorlauf_tage
FROM termine t JOIN lehrkraefte l ON l.id = t.lehrkraft_id WHERE t.status = 'nicht_erschienen'
UNION ALL
SELECT c.termin_id, 'Eingecheckt', c.eingecheckt_am, l.name, t.fach, t.klassenstufe, t.vorlauf_tage
FROM checkins c JOIN termine t ON t.id = c.termin_id JOIN lehrkraefte l ON l.id = t.lehrkraft_id
UNION ALL
SELECT c.termin_id, 'Ausgecheckt', c.ausgecheckt_am, l.name, t.fach, t.klassenstufe, t.vorlauf_tage
FROM checkins c JOIN termine t ON t.id = c.termin_id JOIN lehrkraefte l ON l.id = t.lehrkraft_id
WHERE c.ausgecheckt_am IS NOT NULL
UNION ALL
SELECT c.termin_id, 'Check-out nachgetragen', c.nachgetragen_am, 'Büro', t.fach, t.klassenstufe, t.vorlauf_tage
FROM checkins c JOIN termine t ON t.id = c.termin_id WHERE c.nachgetragen_am IS NOT NULL
UNION ALL
SELECT s.termin_id, 'Stunden korrigiert', s.korrigiert_am, 'Büro', t.fach, t.klassenstufe, t.vorlauf_tage
FROM stunden s JOIN termine t ON t.id = s.termin_id WHERE s.korrigiert_am IS NOT NULL
UNION ALL
SELECT s.termin_id, 'Stunden bestätigt', s.bestaetigt_am, 'Büro', t.fach, t.klassenstufe, t.vorlauf_tage
FROM stunden s JOIN termine t ON t.id = s.termin_id WHERE s.bestaetigt_am IS NOT NULL
UNION ALL
SELECT a.termin_id, 'Abgerechnet', a.abgerechnet_am, 'Buchhaltung', t.fach, t.klassenstufe, t.vorlauf_tage
FROM abrechnungen a JOIN termine t ON t.id = a.termin_id
""".strip()


def _in_ferien(tag: pd.Timestamp) -> bool:
    return any(pd.Timestamp(a) <= tag <= pd.Timestamp(b) for a, b in FERIEN)


def _abrechnungstag(bestaetigt: pd.Timestamp) -> pd.Timestamp:
    """Abrechnung am 3. Werktag des Folgemonats – für alles, was bis Monatsende bestätigt wurde."""
    tag = (bestaetigt + pd.offsets.MonthBegin(1)).normalize()
    werktage = 0
    while True:
        if tag.weekday() < 5:
            werktage += 1
            if werktage == 3:
                return tag + pd.Timedelta(hours=10)
        tag += pd.Timedelta(days=1)


def simulieren(bis: str | pd.Timestamp | None = None, von: str = "2026-02-02", seed: int = 7) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    bis = pd.Timestamp(bis) if bis is not None else pd.Timestamp.now().floor("min")
    lehr = pd.DataFrame({"id": range(1, len(LEHRKRAEFTE) + 1), "name": list(LEHRKRAEFTE)})
    termine, erinn, checkins, stunden, abr = [], [], [], [], []
    tid = 10000
    tage = pd.date_range(von, bis.normalize() + pd.Timedelta(days=14), freq="D")
    for i, tag in enumerate(tage):
        if tag.weekday() == 6:
            continue
        basis = 6 + 4 * i / 300                       # Wachstum: ca. 6 → 10 Termine pro Tag
        if _in_ferien(tag):
            basis *= 0.35
        if tag.weekday() == 5:
            basis *= 0.5
        for _ in range(rng.poisson(basis)):
            tid += 1
            lk = int(rng.integers(1, len(lehr) + 1))
            stunde = int(rng.choice([14, 15, 16, 17, 18]))
            beginn = tag + pd.Timedelta(hours=stunde, minutes=int(rng.choice([0, 30])))
            vorlauf = int(rng.choice([0, 1, 2, 3, 5, 7, 10, 14], p=[.08, .12, .15, .15, .15, .15, .1, .1]))
            gebucht = beginn - pd.Timedelta(days=vorlauf, hours=int(rng.integers(1, 6)))
            if gebucht > bis:
                continue
            fach = str(rng.choice(FAECHER))
            stufe = int(rng.integers(5, 14))
            status, abgesagt = "stattgefunden", None
            r = rng.random()
            if r < 0.04:
                status, abgesagt = "abgesagt", gebucht + (beginn - gebucht) * rng.uniform(0.3, 0.9)
            elif r < 0.04 + (0.12 if vorlauf <= 1 else 0.03):
                status = "nicht_erschienen"
            t = dict(id=f"T{tid}", lehrkraft_id=lk, fach=fach, klassenstufe=stufe, vorlauf_tage=vorlauf,
                     gebucht_am=gebucht, beginn=beginn, dauer_min=int(rng.choice([45, 60, 90])), status=status,
                     abgesagt_am=abgesagt)
            erinnert = beginn - pd.Timedelta(days=1)
            if vorlauf >= 1 and (status != "abgesagt" or abgesagt > erinnert):
                erinn.append(dict(termin_id=t["id"], gesendet_am=erinnert))
            if status == "stattgefunden":
                ein = beginn + pd.Timedelta(minutes=int(rng.integers(-5, 6)))
                aus = ein + pd.Timedelta(minutes=t["dauer_min"] + int(rng.integers(0, 8)))
                vergessen = rng.random() < LEHRKRAEFTE[lehr.name[lk - 1]]
                nachgetragen = korrigiert = None
                if vergessen:
                    nachgetragen = aus + pd.Timedelta(days=float(rng.gamma(2.0, 2.5)))
                    aus_erfasst = None
                    if rng.random() < 0.6:
                        korrigiert = nachgetragen + pd.Timedelta(hours=float(rng.uniform(1, 30)))
                    bestaetigt = (korrigiert or nachgetragen) + pd.Timedelta(hours=float(rng.uniform(2, 48)))
                else:
                    aus_erfasst = aus
                    bestaetigt = aus + pd.Timedelta(hours=float(rng.uniform(18, 72)))
                checkins.append(dict(termin_id=t["id"], eingecheckt_am=ein, ausgecheckt_am=aus_erfasst,
                                     nachgetragen_am=nachgetragen))
                stunden.append(dict(termin_id=t["id"], bestaetigt_am=bestaetigt, korrigiert_am=korrigiert))
                abr.append(dict(termin_id=t["id"], abgerechnet_am=_abrechnungstag(bestaetigt)))
            termine.append(t)

    def bis_jetzt(df, spalten):
        """Alles, was nach dem Stichtag liegt, ist noch nicht passiert → leer lassen bzw. weglassen."""
        df = pd.DataFrame(df)
        for s in spalten:
            df.loc[df[s] > bis, s] = pd.NaT
        return df

    termine = bis_jetzt(termine, ["abgesagt_am"])
    termine.loc[(termine["status"] == "nicht_erschienen") & (termine["beginn"] > bis), "status"] = "geplant"
    termine.loc[(termine["status"] == "stattgefunden") & (termine["beginn"] > bis), "status"] = "geplant"
    termine.loc[(termine["status"] == "abgesagt") & termine["abgesagt_am"].isna(), "status"] = "geplant"
    erinn = pd.DataFrame(erinn)
    erinn = erinn[erinn["gesendet_am"] <= bis]
    checkins = bis_jetzt(checkins, ["ausgecheckt_am", "nachgetragen_am"])
    checkins = checkins[checkins["eingecheckt_am"] <= bis]
    stunden = bis_jetzt(stunden, ["korrigiert_am", "bestaetigt_am"])
    stunden = stunden[stunden["termin_id"].isin(checkins["termin_id"])]
    stunden = stunden[stunden["korrigiert_am"].notna() | stunden["bestaetigt_am"].notna()]
    abr = pd.DataFrame(abr)
    abr = abr[abr["abgerechnet_am"] <= bis]
    return {"lehrkraefte": lehr, "termine": termine, "erinnerungen": erinn,
            "checkins": checkins, "stunden": stunden, "abrechnungen": abr}


def erstellen(bis=None, pfad: Path = DB) -> Path:
    tabellen = simulieren(bis)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if pfad.exists():
        pfad.unlink()
    with sqlite3.connect(pfad) as con:
        for name, df in tabellen.items():
            df = df.copy()
            for s in df.columns:
                if pd.api.types.is_datetime64_any_dtype(df[s]):
                    df[s] = df[s].dt.strftime("%Y-%m-%d %H:%M:%S")
            df.to_sql(name, con, index=False)
    return pfad


def main():
    p = argparse.ArgumentParser(description="Beispiel-Datenbank LernWerk Nachhilfe erzeugen")
    p.add_argument("--bis", default=None, help="Stichtag (Standard: jetzt)")
    a = p.parse_args()
    pfad = erstellen(a.bis)
    with sqlite3.connect(pfad) as con:
        for t in ["termine", "checkins", "stunden", "abrechnungen"]:
            print(f"{t:14s} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>6} Zeilen")
    print(f"Datenbank: {pfad}")


if __name__ == "__main__":
    main()
