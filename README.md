# Process Mining: Kreditantragsprozess einer Bank (BPI Challenge 2017)

> Status: in Arbeit (Start Dezember 2026)

## Ziel
Ein **Process-Mining-Tool**, das jeden Event Log (Case + Activity + Timestamp) analysiert:
Prozesslandkarte, Varianten, Durchlaufzeiten, Engpässe und Schleifen.

**Erster Anwendungsfall:** Kreditantragsprozess einer niederländischen Bank (BPI Challenge 2017) –
mit **3 konkreten Verbesserungen und geschätzter Ersparnis**.

## Business-Fragen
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
Python, pandas, PM4Py, matplotlib, Jupyter, Git

## Ergebnisse
_Folgen nach Abschluss der Analyse._

## Autorin
Dania Ajeti – Wirtschaftsinformatik, TU Darmstadt
