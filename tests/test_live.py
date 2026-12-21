"""Tests für Live-Überwachung und Datenbank-Anbindung."""
import sqlite3

import pandas as pd
import pytest

from pmtool import (Spalten, vorbereiten, fall_status, wartezeit_profil, warnungen,
                    end_schritte_vorschlag, lade_aus_datenbank)
from pmtool import teste_verbindung as verbindung_ok

DATEN = pd.DataFrame({
    "fall": ["1", "1", "1", "2", "2", "3"],
    "schritt": ["Eingang", "Prüfung", "Abgeschlossen", "Eingang", "Prüfung", "Eingang"],
    "zeit": ["2026-01-01 08:00", "2026-01-01 10:00", "2026-01-01 12:00",
             "2026-01-02 08:00", "2026-01-02 10:00", "2026-01-05 08:00"],
})
SP = Spalten("fall", "schritt", "zeit")
JETZT = pd.Timestamp("2026-01-05 10:00", tz="UTC")


def test_offene_faelle():
    log, _ = vorbereiten(DATEN, SP)
    st = fall_status(log, ["Abgeschlossen"], JETZT).set_index("fall")
    assert not st.loc["1", "offen"] and st.loc["2", "offen"] and st.loc["3", "offen"]
    assert st.loc["3", "wartet_seit_h"] == 2


def test_warnung_bei_fester_grenze():
    log, _ = vorbereiten(DATEN, SP)
    st = fall_status(log, ["Abgeschlossen"], JETZT)
    w = warnungen(st, wartezeit_profil(log, min_anzahl=1), feste_grenze_h=24, min_grenze_h=0)
    assert list(w["fall"]) == ["2"]          # wartet seit 3 Tagen bei "Prüfung"


def test_endschritt_wird_am_namen_erkannt():
    log, _ = vorbereiten(DATEN, SP)
    assert "Abgeschlossen" in end_schritte_vorschlag(log)


def test_datenbank(tmp_path):
    db = tmp_path / "firma.db"
    with sqlite3.connect(db) as con:
        DATEN.to_sql("ereignisse", con, index=False)
    url = f"sqlite:///{db}"
    assert verbindung_ok(url)[0]
    assert len(lade_aus_datenbank(url, "SELECT * FROM ereignisse")) == 6
    with pytest.raises(ValueError):
        lade_aus_datenbank(url, "DELETE FROM ereignisse")
