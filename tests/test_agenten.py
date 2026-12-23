"""Tests für Erkenntnisse und KI-Beraterteam – laufen ohne echte Daten, ohne Internet, ohne Ollama."""
import json

import pandas as pd
import pytest

from pmtool import Spalten, vorbereiten
from pmtool.erkenntnisse import fall_ergebnis, fristen, gleichzeitige_schritte, fall_merkmale
from agents.fakten import erstelle_faktenblatt
from agents.modell import Modell, lies_json
from agents.pruefung import pruefe, ersparnis, zahl_lesen
from agents.team import BeraterTeam
from agents.bericht import bericht_markdown


def beispiel_log(n=80):
    """Bestellungen: Hälfte wird nach genau 30 Tagen automatisch storniert, Prüfung manchmal doppelt."""
    zeilen = []
    start = pd.Timestamp("2026-01-01 08:00")
    for i in range(n):
        t = start + pd.Timedelta(hours=7 * i)
        typ = "Firma" if i % 3 == 0 else "Privat"
        schritte = [("Bestellt", 0), ("Angebot erstellt", 1), ("Angebot gesendet", 1 + 1 / 3600)]
        if i % 2 == 0:
            schritte += [("Storniert", 1 + 30 * 24 + (i % 5) / 10)]
        else:
            schritte += [("Geprüft", 30 + i % 7), ("Geprüft", 60 + i % 7) if i % 4 == 1 else ("Geprüft", 31 + i % 7),
                         ("Bezahlt", 100 + (24 if typ == "Firma" else 0))]
        for name, h in schritte:
            zeilen.append({"Nr": str(i), "Schritt": name, "Zeit": t + pd.Timedelta(hours=h),
                           "Bearbeiter": "System" if name == "Storniert" else f"MA{i % 4}", "Kundentyp": typ})
    return pd.DataFrame(zeilen)


SP = Spalten("Nr", "Schritt", "Zeit", ressource="Bearbeiter")


def test_frist_wird_erkannt():
    log, _ = vorbereiten(beispiel_log(), SP)
    f = fristen(log, min_anzahl=20)
    zeile = f[(f.von == "Angebot gesendet") & (f.nach == "Storniert")].iloc[0]
    assert zeile["frist_tage"] == 30.0 and zeile["haupt_ressource"] == "System"


def test_gleichzeitige_schritte():
    log, _ = vorbereiten(beispiel_log(), SP)
    g = gleichzeitige_schritte(log)
    assert ("Angebot erstellt", "Angebot gesendet") in set(zip(g.von, g.nach))


def test_ergebnis_und_merkmale():
    df = beispiel_log()
    log, _ = vorbereiten(df, SP)
    e = fall_ergebnis(log, ["Bezahlt", "Storniert"])
    assert e.value_counts().to_dict() == {"Bezahlt": 40, "Storniert": 40}
    m = fall_merkmale(df, "Nr", ausschliessen=["Schritt", "Zeit", "Bearbeiter"])
    assert list(m.columns) == ["fall", "Kundentyp"]


@pytest.fixture
def fb():
    return erstelle_faktenblatt(beispiel_log(), SP, "Test", None, ["Bezahlt", "Storniert"])


def test_faktenblatt(fb):
    text = fb.text()
    assert "F01 [Überblick] 80 Fälle" in text
    assert "feste Frist oder Automatik" in text
    assert any(f.hebel for f in fb.fakten)
    assert "Kundentyp" in text


def test_zahlen_lesen():
    assert zahl_lesen("8.034") == 8034 and zahl_lesen("30,7") == 30.7 and zahl_lesen("1.234,5") == 1234.5


def _gute_antworten(fb):
    hebel = next(f for f in fb.fakten if f.hebel)
    analyse = {"auffaelligkeiten": [{"id": f"A{i}", "titel": "T", "beschreibung": "Es sind 80 Fälle.",
                                     "fakten": ["F01"], "business_frage": "?"} for i in (1, 2, 3)]}
    ursachen = {"ursachen": [{"id": f"U{i}", "zu": f"A{i}", "vermutung": "V", "begruendung": "B",
                              "fakten": ["F01"], "sicherheit": "mittel", "pruefschritt": "P"} for i in (1, 2, 3)]}
    empf = {"kernaussage": "K", "empfehlungen": [{"id": f"E{i}", "titel": "T", "massnahme": "M", "zu_ursachen": ["U1"],
                                                  "hebel_fakt": hebel.id, "reduktion_prozent": 20,
                                                  "begruendung_annahme": "B", "umsetzung": ["a"], "risiko": "R"}
                                                 for i in (1, 2, 3)]}
    return analyse, ursachen, empf


def test_pruefung_ok_und_ersparnis(fb):
    a, u, e = _gute_antworten(fb)
    assert [b for b in pruefe(fb, a, u, e) if b["schwere"] == "fehler"] == []
    s = ersparnis(fb, e)[0]
    hebel = fb.nach_id()[e["empfehlungen"][0]["hebel_fakt"]].hebel
    assert s["art"] == hebel["art"]


def test_pruefung_findet_erfundene_zahl_und_falsche_id(fb):
    a, u, e = _gute_antworten(fb)
    a["auffaelligkeiten"][0]["beschreibung"] = "Es gehen 4.711 Stunden verloren."
    a["auffaelligkeiten"][1]["fakten"] = ["F99"]
    texte = [b["text"] for b in pruefe(fb, a, u, e)]
    assert any("4711" in t for t in texte) and any("F99" in t for t in texte)


def test_team_mit_attrappe(fb):
    e = BeraterTeam(Modell("attrappe")).starte(fb)
    assert e.kontrolle["urteil"] == "ok" and len(e.empfehlung["empfehlungen"]) == 3
    md = bericht_markdown(e)
    assert "## Empfehlungen" in md and "Anhang: Faktenblatt" in md


class Drehbuch(Modell):
    """Modell mit festgelegten Antworten: erst schlecht, nach Kritik gut."""

    def __init__(self, antworten):
        super().__init__("attrappe")
        self.antworten = antworten

    def chat(self, system, nachricht, json_modus=True):
        rolle = system.split("ROLLE: ")[1].split()[0]
        self.verbrauch["aufrufe"] += 1
        return json.dumps(self.antworten[rolle].pop(0))


def test_ueberarbeitung_nach_kritik(fb):
    a, u, e = _gute_antworten(fb)
    schlecht = json.loads(json.dumps(a))
    schlecht["auffaelligkeiten"][0]["beschreibung"] = "Es gehen 4.711 Stunden verloren."
    m = Drehbuch({"analyse": [schlecht, a], "ursachen": [u, u], "empfehlung": [e, e],
                  "kontrolle": [{"urteil": "ok", "bewertung": "", "kritik": []}] * 2})
    team = BeraterTeam(m)
    erg = team.starte(fb)
    assert erg.runden == 2 and erg.befunde == []
    zweite_analyse = [p for p in team.protokoll if p["agent"] == "analyse"][1]
    assert "4711" in zweite_analyse["eingabe"] and "Überarbeite" in zweite_analyse["eingabe"]


def test_json_aus_text():
    assert lies_json('Hier:\n```json\n{"a": 1}\n```') == {"a": 1}
    assert lies_json('bla {"a": {"b": 2}} bla') == {"a": {"b": 2}}
