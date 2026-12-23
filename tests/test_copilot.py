"""Tests für den Prozess-Copilot: Projekte, Prognose, Beispielfirma, Wochenbericht, Datenbank-Abfrage."""
import sqlite3

import numpy as np
import pandas as pd
import pytest

from copilot import projekte
from copilot.prognose import backtest, vorhersage, wochenreihe, prognose_tabelle
from copilot.benachrichtigung import kennzahlen, wochenbericht
from pmtool import Spalten, vorbereiten, schritt_je_ressource
from pmtool.datenbank import lade_aus_datenbank
from simulation.nachhilfe_institut import erstellen, SQL_EVENTLOG


@pytest.fixture
def arbeitsbereich(tmp_path, monkeypatch):
    monkeypatch.setattr(projekte, "ARBEITSBEREICH", tmp_path)
    return tmp_path


@pytest.fixture(scope="module")
def lernwerk_db(tmp_path_factory):
    return erstellen("2026-12-18 17:30", tmp_path_factory.mktemp("db") / "lernwerk.db")


def test_trend_wird_erkannt():
    werte = np.arange(20, 60, 2.0) + np.tile([1, -1], 10)
    p = vorhersage(pd.Series(werte), 4)
    assert p["methode"] == "Trend" and p["werte"][0] > werte[-1] - 2
    assert set(backtest(werte)) == {"Durchschnitt", "Trend"}


def test_ohne_trend_reicht_durchschnitt():
    werte = np.array([30, 34, 29, 31, 33, 30, 28, 32, 31, 30, 29, 33.0])
    assert abs(vorhersage(pd.Series(werte), 2)["werte"][0] - 31) < 3


def test_zu_wenig_daten():
    with pytest.raises(ValueError):
        vorhersage(pd.Series([1.0, 2.0]))


def test_projekt_speichern_und_laden(arbeitsbereich):
    p = projekte.Projekt(name="Test Firma", spalten={"fall": "a", "schritt": "b", "zeit": "c"}, end_schritte=["X"])
    projekte.speichern(p)
    assert projekte.alle() == ["Test Firma"]
    assert projekte.laden("Test Firma").end_schritte == ["X"]


def test_passwort_aus_umgebungsvariable(monkeypatch):
    monkeypatch.setenv("PM_DB_URL", "sqlite:///x.db")
    assert projekte.Projekt(name="x", db_url="env:PM_DB_URL").echte_db_url() == "sqlite:///x.db"
    monkeypatch.delenv("PM_DB_URL")
    with pytest.raises(ValueError):
        projekte.Projekt(name="x", db_url="env:PM_DB_URL").echte_db_url()


def test_nur_lesen_auch_mit_kommentar(lernwerk_db):
    url = f"sqlite:///{lernwerk_db}"
    assert len(lade_aus_datenbank(url, SQL_EVENTLOG)) > 1000       # beginnt mit Kommentar
    with pytest.raises(ValueError):
        lade_aus_datenbank(url, "-- harmlos?\nDELETE FROM termine")


def test_beispielfirma_zeigt_eingebaute_probleme(lernwerk_db):
    df = pd.read_sql_query(SQL_EVENTLOG, sqlite3.connect(lernwerk_db))
    log, _ = vorbereiten(df, Spalten("fall", "schritt", "zeit", "ressource"))
    r = schritt_je_ressource(log, "Check-out nachgetragen", 20).set_index("ressource")
    assert r.loc["Frau Schulz", "anteil_prozent"] > 3 * r.loc["Frau Becker", "anteil_prozent"]
    assert log["zeit"].max() <= pd.Timestamp("2026-12-18 17:30", tz="UTC")


def test_wochenbericht(lernwerk_db, arbeitsbereich):
    p = projekte.Projekt(name="LW", quelle="datenbank", db_url=f"sqlite:///{lernwerk_db}", sql=SQL_EVENTLOG,
                         spalten={"fall": "fall", "schritt": "schritt", "zeit": "zeit", "ressource": "ressource"},
                         end_schritte=["Abgerechnet", "Nicht erschienen", "Termin abgesagt"])
    log, _ = projekte.event_log(p)
    k = kennzahlen(p, log, echtzeit=False)
    assert k["offen"] > 0 and not k["warnungen"].empty
    text = wochenbericht(p, k)
    assert "Offene Fälle" in text and "Eingecheckt" in text      # vergessener Check-out fällt auf
    t, neu, _ = prognose_tabelle(wochenreihe(log, p.end_schritte), 4)
    assert len(t) == 4 and neu["methode"] in ("Durchschnitt", "Trend")
