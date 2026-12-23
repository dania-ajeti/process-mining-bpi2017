# Process Mining Copilot

Analyse- und Live-Monitor-Tool für beliebige Geschäftsprozesse – mit Fallstudie: Kreditanträge einer Bank (BPI Challenge 2017).

> Status: in Arbeit (Start November 2026)

## Ziel
Ein **Process-Mining-Tool**, das jeden Event Log (Case + Activity + Timestamp) analysiert:
Prozesslandkarte, Varianten, Durchlaufzeiten, Engpässe und Schleifen.

**Erster Anwendungsfall:** Kreditantragsprozess einer niederländischen Bank (BPI Challenge 2017) –
mit **3 konkreten Verbesserungen und geschätzter Ersparnis**.

> 📖 **Schritt-für-Schritt-Anleitung: Installation und Benutzung:** [ANLEITUNG.md](ANLEITUNG.md)
> 🎓 **Vollständige Erklärung mit Beispiel und Einsatz in Firmen:** [ERKLAERUNG.md](ERKLAERUNG.md)

## ⭐ Prozess-Copilot – alles in einer Oberfläche

```bash
.venv/bin/streamlit run copilot_app.py
```

| Bereich | Was er macht |
|---|---|
| ⚙️ Projekte | Eine Firma = ein Projekt; Daten aus Datei oder Datenbank (nur lesend, per SQL) |
| 📊 Analyse | Prozesslandkarte, Varianten, Engpässe, **Fristen-Erkennung**, Nacharbeit, Ergebnisse, Merkmale, Mitarbeiter |
| 🚨 Monitor | Offene Fälle, Warnungen (lernt Grenzen aus der Vergangenheit), Verlauf |
| 🔮 Prognose | Neue/abgeschlossene Fälle der nächsten Wochen; Methode per Backtest gewählt |
| 🤖 KI-Beraterteam | 4 Agenten mit Kontrolle; lokal mit Ollama **kostenlos** |
| 📨 Berichte | Wochenbericht, E-Mail, automatisch jeden Montag |

**Beispielfirma zum Ausprobieren:** „LernWerk Nachhilfe“ (erfunden) mit eigener App-Datenbank – zeigt den echten
Weg in Firmen: mehrere Tabellen → SQL (`UNION ALL`) → Event Log. Das Tool findet die eingebauten Probleme
(vergessene Check-outs bei zwei Lehrkräften, Monatsabrechnung, Ausfälle bei kurzfristigen Terminen) selbst.

**Kosten:** 0 € – alles läuft lokal. **Datenschutz:** Daten bleiben auf dem Rechner, Datenbank nur lesend,
an die KI gehen nur Kennzahlen.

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
| `pmtool/erkenntnisse.py` | Ergebnis je Fall, feste Fristen, doppelt protokollierte Schritte, Fall-Merkmale |
| `agents/` | KI-Beraterteam (Faktenblatt, Modell-Anbindung, Agenten, Prüfung, Bericht) |
| `berater_app.py` | Web-Oberfläche des KI-Beraterteams |
| `copilot/` | Prozess-Copilot: Projekte, Prognose, Wochenbericht/E-Mail, Zeitplan, Seiten der Oberfläche |
| `copilot_app.py` | **Startdatei** des Prozess-Copilots |
| `simulation/nachhilfe_institut.py` | Beispielfirma „LernWerk“ (App-Datenbank + SQL) |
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

## Tool 3: KI-Beraterteam (Multi-Agenten-System)

Vier KI-Agenten werten einen Event Log aus – wie ein Beraterteam. **Alle Zahlen rechnet Python**, die KI interpretiert nur.

```
Event Log → Faktenblatt (Python, F01 … F23) → Analyse-Agent → Ursachen-Agent → Empfehlungs-Agent
          → Prüfung durch Code (erfundene Zahlen? falsche Bezüge?) → Kontroll-Agent
          → bei Fehlern: Überarbeitung (max. 2 Runden) → Bericht + vollständiges Protokoll
```

| Agent | Aufgabe |
|---|---|
| Analyse | 3–5 wichtigste Auffälligkeiten, jede mit Fakten-ID belegt |
| Ursachen | Wahrscheinlichste Ursache, Sicherheit (hoch/mittel/niedrig), Prüfschritt |
| Empfehlung | Genau 3 Maßnahmen; schätzt nur die Reduktion in % – die Ersparnis in € rechnet Python |
| Kontrolle | Qualitätssicherung: prüft Belege, Deutung, Realismus; schickt bei Fehlern zurück |

**Modell frei wählbar:** Ollama (lokal, kostenlos, Daten bleiben auf dem Rechner), Claude (volle Leistung), jeder OpenAI-kompatible Anbieter – oder `attrappe` zum Testen ohne KI.

```bash
.venv/bin/streamlit run berater_app.py                              # Web-Oberfläche
.venv/bin/python -m agents --beispiel                               # Kommandozeile, Ollama
.venv/bin/python -m agents --beispiel --anbieter attrappe           # Test ohne KI
```
Bericht und Protokoll landen in `reports/`.

**Designentscheidungen**
- *Keine erfundenen Zahlen:* Agenten müssen Fakten-IDs zitieren; Code prüft jede Zahl gegen das Faktenblatt.
- *Fristen erkennen:* Wartezeiten, die fast immer gleich lang sind, werden als Frist/Automatik markiert – damit die KI sie nicht als „langsame Mitarbeiter“ deutet.
- *Nachvollziehbar:* Jede Eingabe und Antwort jedes Agenten wird im Protokoll gespeichert.
- *Datenschutz:* An die KI gehen nur Kennzahlen, keine Rohdaten; mit Ollama verlässt nichts den Rechner.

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
- **Größter Engpass:** Zwischen „Antrag fertig“ (`A_Complete`) und „Abgebrochen“ (`A_Cancelled`) vergehen im Median **30,7 Tage** (8.034 Fälle). 86 % dieser Fälle werden genau nach ca. 30 Tagen storniert, fast immer durch `User_1` → eine **automatische Frist**: Kunden melden sich nach dem Angebot nicht mehr, und der Antrag verfällt.
- **Jeder dritte Antrag (33,1 %) endet als abgebrochen** – im Median nach 31,6 Tagen; angenommene Anträge brauchen 14,8 Tage.
- **37 %** der Anträge werden mehrfach geprüft (`A_Validating`).

_Ausführliche Analyse und Empfehlungen folgen._

## Autorin
Dania Danina Ajeti – Wirtschaftsinformatik, TU Darmstadt
