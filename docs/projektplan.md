# Projektplan

## Was baue ich?

Ein **Process-Mining-Tool**, das jeden Prozess analysieren kann – egal aus welchem System
(Bank, Versicherung, Online-Shop, Arbeit).

```
Daten aus irgendeinem System  ──►  Event Log (Case + Activity + Timestamp)  ──►  MEIN TOOL  ──►  Analyse
```

**Das Tool zeigt automatisch:**
- Prozesslandkarte (wie läuft der Prozess wirklich?)
- Varianten (welche Wege gibt es?)
- Durchlaufzeiten (wie lange dauert ein Fall?)
- Engpässe (wo wird gewartet?)
- Schleifen (wo wird doppelt gearbeitet?)

**Erster Testfall:** Kreditanträge einer Bank (BPI Challenge 2017).

## Die 3 Etappen

| Etappe | Was | Ergebnis | Zeitraum |
|---|---|---|---|
| **A – Lernen** | Analyse einmal Schritt für Schritt am Bank-Datensatz machen | Notebooks 01–05 | Dez 2026 – März 2027 |
| **B – Tool bauen** | Den Code aus Etappe A in allgemeine Funktionen + eine kleine App packen | Tool: CSV hochladen → Analyse | April – Juni 2027 |
| **C – Zeigen** | Zweiter Datensatz als Beweis, Bericht, Folien, LinkedIn | Fertiges Portfolio | Juli – Aug 2027 |

## Etappe A im Detail

| Schritt | Notebook | Inhalt | Status |
|---|---|---|---|
| A1 | `01_daten_laden.ipynb` | Daten laden, Spalten verstehen | 🟡 fast fertig |
| A2 | `01_daten_laden.ipynb` | Datenqualität prüfen und bereinigen | ⏳ |
| A3 | `02_prozess_entdecken.ipynb` | Prozesslandkarte, Varianten | ⏳ |
| A4 | `03_analyse.ipynb` | Durchlaufzeiten, Engpässe, Schleifen | ⏳ |
| A5 | `04_ursachen.ipynb` | Warum dauern manche Fälle lange? | ⏳ |
| A6 | `05_business_case.ipynb` | 3 Verbesserungen + Ersparnis in € | ⏳ |

## Erledigt
- [x] Projektordner und GitHub-Repo (dania-ajeti/process-mining-bpi2017)
- [x] Datensatz heruntergeladen
- [x] Python-Umgebung (.venv) eingerichtet
- [x] Daten geladen: 1.202.267 Events, 31.509 Fälle, 19 Spalten
- [x] Tool Version 1 (app.py + pmtool) – von Claude gebaut, an BPI 2017 getestet
- [x] Tool 2: Process-Monitor (monitor_app.py, Datenbank-Anbindung, Warnungen, Simulation) – von Claude gebaut

## Monats-Recap Dezember 2026
_Am Monatsende ausfüllen: Was erreicht, was nicht, was verschiebt sich?_

## Regeln
- Keine Firmendaten (z. B. von der Arbeit) ohne ausdrückliche Erlaubnis verwenden
- Daten nie auf GitHub hochladen (.gitignore)
