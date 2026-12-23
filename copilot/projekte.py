"""Projekte: ein Projekt = ein Prozess einer Firma (z. B. „Nachhilfe-Institut – Termine“).

Jedes Projekt wird als Ordner in `arbeitsbereich/` gespeichert:
    arbeitsbereich/<projekt>/projekt.json   Einstellungen (Spalten, Ergebnis-Schritte, Kosten, KI …)
    arbeitsbereich/<projekt>/daten.csv      hochgeladene Daten (nur bei Quelle „datei“)
    arbeitsbereich/<projekt>/berichte/      KI-Berichte und Wochenberichte

Der Ordner `arbeitsbereich/` steht in .gitignore – Firmendaten kommen nie auf GitHub.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

import pandas as pd

from pmtool import Spalten, lade_datei, vorbereiten

ORDNER = Path(__file__).resolve().parent.parent
ARBEITSBEREICH = Path(os.getenv("COPILOT_ARBEITSBEREICH", ORDNER / "arbeitsbereich"))


@dataclass
class Projekt:
    name: str
    beschreibung: str = ""
    quelle: str = "datei"                  # "datei" oder "datenbank"
    datei: str | None = None               # Pfad (relativ zum Projektordner oder absolut)
    db_url: str | None = None              # z. B. "sqlite:///…" oder "env:PM_DB_URL" (Passwort nie in die Datei!)
    sql: str | None = None
    spalten: dict = field(default_factory=dict)          # fall, schritt, zeit, ressource, lifecycle
    lifecycle_werte: list = field(default_factory=list)
    ergebnis_schritte: list = field(default_factory=list)  # bestimmen das Ergebnis eines Falls
    end_schritte: list = field(default_factory=list)       # danach gilt ein Fall als abgeschlossen
    minuten_pro_ausfuehrung: float = 10
    stundensatz_eur: float = 45
    ki_anbieter: str = "ollama"
    ki_modell: str = ""
    email_an: str = ""

    # ------------------------------------------------------------------ Pfade
    @property
    def ordner(self) -> Path:
        return ARBEITSBEREICH / ordnername(self.name)

    @property
    def berichte(self) -> Path:
        p = self.ordner / "berichte"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def datei_pfad(self) -> Path | None:
        if not self.datei:
            return None
        p = Path(self.datei)
        return p if p.is_absolute() else self.ordner / p

    def spalten_obj(self) -> Spalten:
        s = self.spalten
        return Spalten(s["fall"], s["schritt"], s["zeit"], s.get("ressource") or None, s.get("lifecycle") or None)

    def echte_db_url(self) -> str:
        """'env:PM_DB_URL' → Wert der Umgebungsvariable (so steht das Passwort nie in projekt.json)."""
        url = self.db_url or ""
        if url.startswith("env:"):
            wert = os.getenv(url[4:])
            if not wert:
                raise ValueError(f"Umgebungsvariable {url[4:]} ist nicht gesetzt.")
            return wert
        return url


def ordnername(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9ÄÖÜäöüß_-]+", "_", name).strip("_") or "projekt"


# ---------------------------------------------------------------------- speichern & laden
def speichern(p: Projekt) -> Path:
    p.ordner.mkdir(parents=True, exist_ok=True)
    ziel = p.ordner / "projekt.json"
    ziel.write_text(json.dumps(asdict(p), ensure_ascii=False, indent=2), encoding="utf-8")
    return ziel


def laden(name: str) -> Projekt:
    daten = json.loads((ARBEITSBEREICH / ordnername(name) / "projekt.json").read_text(encoding="utf-8"))
    return Projekt(**daten)


def alle() -> list[str]:
    if not ARBEITSBEREICH.exists():
        return []
    namen = []
    for d in sorted(ARBEITSBEREICH.iterdir()):
        f = d / "projekt.json"
        if f.exists():
            namen.append(json.loads(f.read_text(encoding="utf-8"))["name"])
    return namen


# ---------------------------------------------------------------------- Daten
def rohdaten(p: Projekt) -> pd.DataFrame:
    """Holt die Daten – aus der Datei oder (nur lesend) aus der Firmendatenbank."""
    if p.quelle == "datenbank":
        from pmtool.datenbank import lade_aus_datenbank
        return lade_aus_datenbank(p.echte_db_url(), p.sql or "")
    pfad = p.datei_pfad()
    if not pfad or not pfad.exists():
        raise FileNotFoundError(f"Datei nicht gefunden: {pfad}")
    return lade_datei(str(pfad), pfad.name)


def event_log(p: Projekt, df: pd.DataFrame | None = None):
    """Rohdaten → einheitlicher Event Log (fall, schritt, zeit, ressource) + Info zur Datenqualität."""
    df = rohdaten(p) if df is None else df
    return vorbereiten(df, p.spalten_obj(), p.lifecycle_werte or None)


# ---------------------------------------------------------------------- Beispielprojekte
def beispiel_lernwerk(bis="2026-12-18 17:30") -> Projekt:
    """Beispiel: erfundenes Nachhilfe-Institut „LernWerk“ mit eigener App-Datenbank (SQLite).

    Zeigt den echten Weg in einer Firma: Daten liegen in mehreren Tabellen, eine SQL-Abfrage
    macht daraus den Event Log. `bis` = Stichtag der Simulation (fest, damit die Zahlen zur ERKLAERUNG.md passen;
    None = bis jetzt, für eine Live-Vorführung).
    """
    from simulation.nachhilfe_institut import erstellen, SQL_EVENTLOG
    db = erstellen(bis)
    p = Projekt(
        name="Beispiel LernWerk Nachhilfe",
        beschreibung="Erfundenes Nachhilfe-Institut: Termine von der Buchung über Check-in/-out und "
                     "Stundenbestätigung bis zur monatlichen Abrechnung. Daten kommen per SQL aus der App-Datenbank.",
        quelle="datenbank", db_url=f"sqlite:///{db}", sql=SQL_EVENTLOG,
        spalten={"fall": "fall", "schritt": "schritt", "zeit": "zeit", "ressource": "ressource"},
        ergebnis_schritte=["Abgerechnet", "Nicht erschienen", "Termin abgesagt"],
        end_schritte=["Abgerechnet", "Nicht erschienen", "Termin abgesagt"],
        minuten_pro_ausfuehrung=15, stundensatz_eur=25,
    )
    speichern(p)
    return p


def beispiel_bank() -> Projekt | None:
    """Beispiel: Kreditanträge (BPI 2017) – nur wenn der Datensatz in data/raw liegt."""
    xes = ORDNER / "data" / "raw" / "BPI Challenge 2017.xes.gz"
    cache = ORDNER / "data" / "processed" / "bpi2017.parquet"
    if not (xes.exists() or cache.exists()):
        return None
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        lade_datei(str(xes), xes.name).to_parquet(cache)
    p = Projekt(
        name="Beispiel Bank Kreditanträge",
        beschreibung="BPI Challenge 2017: Kreditanträge einer niederländischen Bank (echte, anonymisierte Daten).",
        quelle="datei", datei=str(cache),
        spalten={"fall": "case:concept:name", "schritt": "concept:name", "zeit": "time:timestamp",
                 "ressource": "org:resource", "lifecycle": "lifecycle:transition"},
        lifecycle_werte=["complete"],
        ergebnis_schritte=["A_Pending", "A_Denied", "A_Cancelled"],
        end_schritte=["A_Pending", "A_Denied", "A_Cancelled", "O_Cancelled", "O_Refused"],
    )
    speichern(p)
    return p
