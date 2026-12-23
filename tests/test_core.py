"""Tests mit einem kleinen, selbst gebauten Event Log (läuft ohne echte Daten)."""
import pandas as pd

from pmtool import (Spalten, vorbereiten, steckbrief, fall_tabelle, varianten,
                    kanten, engpaesse, schleifen, kosten_schleifen, prozesslandkarte_dot,
                    vorschlag_spalten)

DATEN = pd.DataFrame({
    "Bestellnr": ["1", "1", "1", "2", "2", "2", "2", "3", "3"],
    "Aktivität": ["Bestellt", "Geprüft", "Versendet",
                  "Bestellt", "Geprüft", "Geprüft", "Versendet",
                  "Bestellt", "Storniert"],
    "Zeitstempel": ["2026-01-01 08:00", "2026-01-01 10:00", "2026-01-02 08:00",
                    "2026-01-03 08:00", "2026-01-03 12:00", "2026-01-04 12:00", "2026-01-05 08:00",
                    "2026-01-06 08:00", "2026-01-06 09:00"],
})
SP = Spalten(fall="Bestellnr", schritt="Aktivität", zeit="Zeitstempel")


def test_vorschlag_erkennt_deutsche_spalten():
    v = vorschlag_spalten(DATEN)
    assert v["fall"] == "Bestellnr" and v["schritt"] == "Aktivität" and v["zeit"] == "Zeitstempel"


def test_steckbrief():
    log, info = vorbereiten(DATEN, SP)
    sb = steckbrief(log)
    assert sb["faelle"] == 3 and sb["events"] == 9 and sb["schritte"] == 4
    assert info["unvollstaendig_entfernt"] == 0


def test_varianten_und_dauer():
    log, _ = vorbereiten(DATEN, SP)
    f = fall_tabelle(log)
    assert round(f.set_index("fall").loc["1", "dauer_tage"], 3) == 1.0
    assert varianten(f)["faelle"].sum() == 3


def test_kanten_und_engpass():
    log, _ = vorbereiten(DATEN, SP)
    k = kanten(log)
    zeile = k[(k.von == "Geprüft") & (k.nach == "Versendet")].iloc[0]
    assert zeile["anzahl"] == 2
    assert engpaesse(k, min_anzahl=1).iloc[0]["warte_summe_h"] > 0


def test_schleifen_und_kosten():
    log, _ = vorbereiten(DATEN, SP)
    s = schleifen(log)
    assert list(s["schritt"]) == ["Geprüft"]
    assert s.iloc[0]["zusaetzliche_ausfuehrungen"] == 1
    k = kosten_schleifen(s, minuten_pro_ausfuehrung=30, stundensatz_eur=40)
    assert k.iloc[0]["kosten_eur"] == 20


def test_prozesslandkarte():
    log, _ = vorbereiten(DATEN, SP)
    dot = prozesslandkarte_dot(log, kanten(log))
    assert dot.startswith("digraph") and '"Bestellt" -> "Geprüft"' in dot


def test_fehlende_zeit_wird_entfernt():
    kaputt = DATEN.copy()
    kaputt.loc[0, "Zeitstempel"] = None
    _, info = vorbereiten(kaputt, SP)
    assert info["unvollstaendig_entfernt"] == 1


def test_schritt_je_ressource():
    d = DATEN.assign(Mitarbeiter=["A", "A", "A", "B", "B", "B", "B", "A", "A"])
    log, _ = vorbereiten(d, Spalten("Bestellnr", "Aktivität", "Zeitstempel", ressource="Mitarbeiter"))
    from pmtool import schritt_je_ressource
    r = schritt_je_ressource(log, "Storniert", min_faelle=1).set_index("ressource")
    assert r.loc["A", "anteil_prozent"] == 50.0 and r.loc["B", "anteil_prozent"] == 0.0
