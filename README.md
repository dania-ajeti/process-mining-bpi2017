# Process-Mining-Tool – mit Fallstudie Kreditanträge (BPI Challenge 2017)

> Status: in Arbeit (Start Dezember 2026)

## Ziel
Ein **Process-Mining-Tool**, das jeden Event Log (Case + Activity + Timestamp) analysiert:
Prozesslandkarte, Varianten, Durchlaufzeiten, Engpässe und Schleifen.

**Erster Anwendungsfall:** Kreditantragsprozess einer niederländischen Bank (BPI Challenge 2017) –
mit **3 konkreten Verbesserungen und geschätzter Ersparnis**.

## Das Tool

Eine Web-App, die **jeden Event Log** analysiert – egal aus welchem System (Bank, Versicherung, Online-Shop …).

| Funktion | Was sie zeigt |
|---|---|
| Upload | CSV, Excel, Parquet oder XES |
| Spaltenzuordnung | Fall, Schritt, Zeit (+ optional Mitarbeiter, Lifecycle) – wird automatisch vorgeschlagen |
| Datenqualität | Steckbrief, fehlende Werte, Häufigkeit der Schritte |
| Prozesslandkarte | Wie der Prozess wirklich abläuft (Häufigkeit oder Wartezeit) |
| Varianten | Die häufigsten Abläufe und ihre Dauer |
| Durchlaufzeiten | Verteilung, Median, 90 %-Wert, Dauer nach Endergebnis |
| Engpässe | Übergänge mit der größten Gesamtwartezeit |
| Schleifen & Kosten | Wiederholte Schritte, umgerechnet in Stunden und € pro Jahr |

Die Daten bleiben auf dem eigenen Rechner – nichts wird hochgeladen.

![Prozesslandkarte](docs/bilder/analyse_prozesslandkarte.png)
![Engpässe](docs/bilder/analyse_engpaesse.png)

### Starten
```bash
python3 -m venv .venv                      # einmalig
.venv/bin/pip install -r requirements.txt  # einmalig
.venv/bin/streamlit run app.py             # Tool starten → öffnet sich im Browser
```

### Tests
```bash
.venv/bin/python -m pytest tests
```

### Aufbau
| Datei | Inhalt |
|---|---|
| `pmtool/core.py` | Analyse-Kern: allgemeine Funktionen für jeden Event Log |
| `app.py` | Web-Oberfläche (Streamlit) |
| `pmtool/live.py` | Live-Logik: offene Fälle, Erfahrungswerte, Warnungen |
| `pmtool/datenbank.py` | Datenbank-Anbindung (nur Lese-Abfragen) |
| `monitor_app.py` | Web-Oberfläche des Process-Monitors |
| `simulation/` | Simulierte Bank-Datenbank zum Testen |
| `tests/` | Automatische Tests mit kleinen Beispiel-Logs |

## Tool 2: Process-Monitor (Live-Überwachung)

Verbindet sich **direkt mit der Datenbank eines Unternehmens** und überwacht laufende Prozesse.

| Funktion | Was sie macht |
|---|---|
| Datenbank-Anbindung | PostgreSQL, MySQL, SQL Server, SQLite … über eine Verbindungs-URL + SQL-Abfrage (nur Lesen) |
| Live-Dashboard | Offene Fälle, wo sie gerade stehen, wie lange sie schon warten |
| Warnungen | Fälle, die länger warten als üblich (aus Erfahrungswerten gelernt) – 🟠 Achtung / 🔴 Kritisch, als CSV exportierbar |
| Verlauf | Neue vs. abgeschlossene Fälle pro Woche – zeigt, ob sich Arbeit staut |
| Historische Analyse | Engpässe, Varianten, Durchlaufzeiten auf allen bisherigen Daten |
| Automatische Aktualisierung | Holt alle 10 Sekunden bis 15 Minuten neue Daten |

![Process-Monitor](docs/bilder/monitor_warnungen.png)

### Ausprobieren mit simulierter Bank-Datenbank
```bash
.venv/bin/python -m simulation.bank_datenbank erstellen   # einmalig: Bank-Datenbank aus BPI-Daten bauen
.venv/bin/python -m simulation.bank_datenbank laufen      # Terminal 1: spielt laufend neue Ereignisse ein
.venv/bin/streamlit run monitor_app.py                    # Terminal 2: Monitor starten
```
Die Simulation spielt alle 5 Sekunden einen Tag Bankgeschäft ein – der Monitor zeigt live, welche Anträge hängen bleiben.

### Im echten Unternehmen
- Verbindungs-URL über Umgebungsvariable `PM_DB_URL` setzen (Passwort nicht in den Code schreiben)
- Einen Datenbank-Nutzer **nur mit Leserechten** verwenden
- Nur mit Freigabe von IT und Datenschutz einsetzen

## Business-Fragen (Fallstudie Bank)
1. Wie lange dauert ein Kreditantrag von Eingang bis Entscheidung – und wo geht Zeit verloren?
2. Warum brechen Kunden ab (`A_Cancelled`), und was kostet das die Bank?
3. Welche Schleifen und Nacharbeiten verursachen unnötigen Aufwand?

## Datensatz
BPI Challenge 2017 (öffentlich, 4TU.ResearchData). Ca. 31.500 Anträge, ca. 1,2 Mio. Events.
Die Daten liegen **nicht** im Repository (siehe `data/README.md`).

## Projektstruktur
| Ordner | Inhalt |
|---|---|
| `data/raw/` | Originaldatensatz (nicht im Repo) |
| `data/processed/` | Bereinigte Daten, z. B. Parquet (nicht im Repo) |
| `notebooks/` | Ein Notebook pro Phase |
| `reports/` | Bericht im Beraterstil, Grafiken in `reports/figures/` |
| `slides/` | Präsentation (ca. 10 Folien) |
| `docs/` | Glossar, Projektplan, Notizen |
| `pmtool/` | Analyse-Kern des Tools |
| `app.py` | Web-App |

## Phasen
| # | Phase | Notebook | Status |
|---|---|---|---|
| 1 | Grundlagen Process Mining | – (`docs/glossar.md`) | ⏳ |
| 2 | Daten laden, prüfen, bereinigen | `01_daten_laden.ipynb` | ⏳ |
| 3 | Prozess sichtbar machen | `02_prozess_entdecken.ipynb` | ⏳ |
| 4 | Analyse (Durchlaufzeiten, Engpässe, Schleifen, Regelverstöße) | `03_analyse.ipynb` | ⏳ |
| 5 | Ursachenanalyse | `04_ursachen.ipynb` | ⏳ |
| 6 | Empfehlungen mit Business Case | `05_business_case.ipynb` | ⏳ |
| 7 | Präsentation | `reports/`, `slides/` | ⏳ |

## Tools
Python, pandas, PM4Py, SQL/SQLAlchemy, Streamlit, Altair, Jupyter, pytest, Git

## Erste Ergebnisse (Fallstudie Bank)
- Ein Kreditantrag dauert im Median **19 Tage**.
- **Größter Engpass:** Zwischen „Antrag fertig“ (`A_Complete`) und „Abgebrochen“ (`A_Cancelled`) vergehen im Median **31 Tage** (8.034 Fälle) – die Bank wartet lange auf Kunden, die sich nicht mehr melden.
- **37 %** der Anträge werden mehrfach geprüft (`A_Validating`).

_Ausführliche Analyse und Empfehlungen folgen._

## Autorin
Dania Ajeti – Wirtschaftsinformatik, TU Darmstadt
