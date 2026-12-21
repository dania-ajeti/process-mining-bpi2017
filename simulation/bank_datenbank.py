"""Simulierte Bank-Datenbank zum Testen des Live-Monitors.

Baut aus dem BPI-2017-Datensatz eine SQLite-Datenbank, die sich wie das System einer Bank
verhält: Neue Ereignisse kommen nach und nach hinzu, so als ob die Kreditanträge gerade
bearbeitet würden.

Benutzung (im Projektordner):
  .venv/bin/python -m simulation.bank_datenbank erstellen     # einmalig, ca. 1 Minute
  .venv/bin/python -m simulation.bank_datenbank laufen        # spielt neue Ereignisse ein
"""
from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

import pandas as pd

ORDNER = Path(__file__).resolve().parent.parent
QUELLE = ORDNER / "data" / "raw" / "BPI Challenge 2017.xes.gz"
DB = ORDNER / "data" / "bank_simulation.db"
FORMAT = "%Y-%m-%d %H:%M:%S"


def erstellen(start: str = "2016-06-01") -> None:
    import pm4py
    print("Lese BPI-Datensatz … (ca. 1 Minute)")
    df = pm4py.read_xes(str(QUELLE))
    df = df[df["lifecycle:transition"] == "complete"]
    tabelle = pd.DataFrame({
        "fall_id": df["case:concept:name"],
        "aktivitaet": df["concept:name"],
        "zeitstempel": df["time:timestamp"].dt.tz_convert("UTC").dt.strftime(FORMAT),
        "mitarbeiter": df["org:resource"],
        "herkunft": df["EventOrigin"],
        "kreditbetrag": df["case:RequestedAmount"],
        "kreditzweck": df["case:LoanGoal"],
    }).sort_values("zeitstempel")

    DB.parent.mkdir(parents=True, exist_ok=True)
    if DB.exists():
        DB.unlink()
    with sqlite3.connect(DB) as con:
        con.execute("PRAGMA journal_mode=WAL")
        tabelle.to_sql("_alle_ereignisse", con, index=False)          # Hilfstabelle der Simulation
        con.execute(f"CREATE TABLE ereignisse AS SELECT * FROM _alle_ereignisse WHERE zeitstempel <= '{start}'")
        con.execute("CREATE INDEX idx_zeit ON _alle_ereignisse(zeitstempel)")
        con.execute("CREATE TABLE sim_uhr (jetzt TEXT)")
        con.execute("INSERT INTO sim_uhr VALUES (?)", (f"{start} 00:00:00",))
        n = con.execute("SELECT COUNT(*) FROM ereignisse").fetchone()[0]
    print(f"Fertig: {DB.name} – Startdatum {start}, {n:,} Ereignisse bisher.".replace(",", "."))


def laufen(tage_pro_schritt: float = 1.0, sekunden: float = 5.0) -> None:
    """Spielt alle `sekunden` Sekunden die Ereignisse der nächsten `tage_pro_schritt` Tage ein."""
    if not DB.exists():
        raise SystemExit("Datenbank fehlt – zuerst: python -m simulation.bank_datenbank erstellen")
    print("Simulation läuft. Beenden mit Ctrl + C.")
    with sqlite3.connect(DB) as con:
        con.execute("PRAGMA journal_mode=WAL")
        ende = con.execute("SELECT MAX(zeitstempel) FROM _alle_ereignisse").fetchone()[0]
        while True:
            alt = pd.Timestamp(con.execute("SELECT jetzt FROM sim_uhr").fetchone()[0])
            neu = alt + pd.Timedelta(days=tage_pro_schritt)
            con.execute("INSERT INTO ereignisse SELECT * FROM _alle_ereignisse "
                        "WHERE zeitstempel > ? AND zeitstempel <= ?", (alt.strftime(FORMAT), neu.strftime(FORMAT)))
            anzahl = con.execute("SELECT changes()").fetchone()[0]
            con.execute("UPDATE sim_uhr SET jetzt = ?", (neu.strftime(FORMAT),))
            con.commit()
            print(f"{neu:%d.%m.%Y}: {anzahl} neue Ereignisse")
            if neu.strftime(FORMAT) >= ende:
                print("Ende der Daten erreicht.")
                break
            time.sleep(sekunden)


def zuruecksetzen(start: str = "2016-06-01") -> None:
    with sqlite3.connect(DB) as con:
        con.execute("DELETE FROM ereignisse")
        con.execute("INSERT INTO ereignisse SELECT * FROM _alle_ereignisse WHERE zeitstempel <= ?", (start,))
        con.execute("UPDATE sim_uhr SET jetzt = ?", (f"{start} 00:00:00",))
    print(f"Zurückgesetzt auf {start}.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Simulierte Bank-Datenbank")
    p.add_argument("befehl", choices=["erstellen", "laufen", "zuruecksetzen"])
    p.add_argument("--start", default="2016-06-01", help="Startdatum der Simulation")
    p.add_argument("--tage", type=float, default=1.0, help="Simulierte Tage pro Schritt")
    p.add_argument("--sekunden", type=float, default=5.0, help="Echte Sekunden zwischen den Schritten")
    a = p.parse_args()
    if a.befehl == "erstellen":
        erstellen(a.start)
    elif a.befehl == "laufen":
        laufen(a.tage, a.sekunden)
    else:
        zuruecksetzen(a.start)
