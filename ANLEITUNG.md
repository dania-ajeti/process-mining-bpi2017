# Anleitung: Installation und Benutzung

> **Neu:** Alles in einer Oberfläche – `.venv/bin/streamlit run copilot_app.py`. Vollständige Erklärung mit Beispiel: [ERKLAERUNG.md](ERKLAERUNG.md).

## Teil A – Einmalige Einrichtung (neuer Rechner)

```bash
git clone https://github.com/dania-ajeti/process-mining-copilot.git
cd process-mining-copilot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Danach den Datensatz `BPI Challenge 2017.xes.gz` (4TU.ResearchData) nach `data/raw/` legen.

---

## Teil B – Tool 1 benutzen: Analyse

**Starten** (im Projektordner):
```bash
.venv/bin/streamlit run app.py
```
Der Browser öffnet sich. Beenden: im Terminal **Ctrl + C**.

| Schritt | Wo | Was |
|---|---|---|
| 1 | Seitenleiste | **Beispiel** einschalten *oder* eigene Datei hochladen (CSV, Excel, Parquet, XES) |
| 2 | Seitenleiste | Spalten prüfen: **Fall**, **Schritt**, **Zeit** (werden vorgeschlagen) |
| 3 | Seitenleiste | Bei Lifecycle „complete“ auswählen (falls vorhanden) |
| 4 | Seitenleiste | Kosten eintragen: Stundensatz, Minuten pro Wiederholung |
| 5 | Reiter | Ergebnisse lesen (siehe unten) |

| Reiter | Frage, die er beantwortet |
|---|---|
| 📋 Datenqualität | Sind die Daten vollständig? |
| 🗺️ Prozesslandkarte | Wie läuft der Prozess wirklich? |
| 🔀 Varianten | Welche Abläufe gibt es, welcher ist der Standard? |
| ⏱️ Durchlaufzeiten | Wie lange dauert ein Fall? |
| 🚧 Engpässe | Wo geht am meisten Zeit verloren? |
| 🔁 Schleifen & Kosten | Wo wird doppelt gearbeitet, was kostet das? |

**Eigene Daten** brauchen mindestens drei Spalten, z. B. als CSV:
```
Fallnummer;Schritt;Zeitstempel
1001;Auftrag erhalten;2026-01-15 09:30
1001;Auftrag geprüft;2026-01-15 14:10
1001;Versendet;2026-01-17 08:00
```

---

## Teil C – Tool 2 benutzen: Process-Monitor

### Mit der simulierten Bank (zum Testen und Vorführen)
**Terminal 1:**
```bash
.venv/bin/python -m simulation.bank_datenbank erstellen    # nur beim ersten Mal (ca. 1 Min.)
.venv/bin/python -m simulation.bank_datenbank laufen       # spielt laufend neue Ereignisse ein
```
**Terminal 2:**
```bash
.venv/bin/streamlit run monitor_app.py
```
Zurück auf Anfang: `.venv/bin/python -m simulation.bank_datenbank zuruecksetzen`

### Mit einer echten Unternehmensdatenbank
1. **Erlaubnis** von Fachbereich, IT und Datenschutz einholen
2. Von der IT einen Datenbank-Nutzer **nur mit Leserechten** bekommen
3. Verbindung als Umgebungsvariable setzen (Passwort nie in den Code):
   ```bash
   export PM_DB_URL="postgresql+psycopg2://nutzer:passwort@server:5432/datenbank"
   .venv/bin/streamlit run monitor_app.py
   ```
4. In der Seitenleiste eine **SQL-Abfrage** eintragen, die Fall, Schritt und Zeit liefert, z. B.:
   ```sql
   SELECT bestell_nr AS fall, 'Bestellt' AS schritt, bestellt_am AS zeit FROM bestellungen
   UNION ALL
   SELECT bestell_nr, 'Versendet', versendet_am FROM versand
   ```
5. Endschritte und Warnregeln einstellen – fertig.

| Reiter | Zeigt |
|---|---|
| ⚠️ Warnungen | Fälle, die länger warten als üblich (CSV-Download) |
| 📋 Offene Fälle | Wo die laufenden Fälle gerade stehen |
| 📈 Verlauf | Neue vs. abgeschlossene Fälle pro Woche |
| 📚 Historische Analyse | Engpässe, Varianten, Erfahrungswerte |

---

## Teil D – Tool 3: KI-Beraterteam

**Einmalig (lokal, kostenlos):** Ollama von ollama.com installieren, dann im Terminal:
```bash
ollama pull qwen2.5:7b        # ca. 4,7 GB – bei 8 GB RAM lieber: ollama pull qwen2.5:3b
```
**Starten:**
```bash
.venv/bin/streamlit run berater_app.py
```
| Schritt | Wo | Was |
|---|---|---|
| 1 | Seitenleiste | Daten wie in Tool 1 (Beispiel ist voreingestellt) |
| 2 | Seitenleiste | **Ergebnis-Schritte** prüfen (bei der Bank: A_Pending, A_Denied, A_Cancelled) |
| 3 | Seitenleiste | Anbieter wählen: Ollama (kostenlos) oder Claude (volle Leistung, API-Schlüssel) |
| 4 | Hauptbereich | Faktenblatt ansehen → **Beraterteam starten** |
| 5 | Reiter | Bericht lesen, Ablauf der Agenten nachvollziehen, herunterladen |

**Volle Leistung für den finalen Bericht** (kostet wenige Cent, Ausgabenlimit beim Anbieter setzen):
```bash
export ANTHROPIC_API_KEY="…"   # nie in den Code schreiben
.venv/bin/python -m agents --beispiel --anbieter anthropic
```

---

## Spickzettel – die wichtigsten Befehle

| Was | Befehl |
|---|---|
| In den Projektordner | `cd ~/GitHub-Projekte/process-mining-bpi2017` |
| Analyse-Tool starten | `.venv/bin/streamlit run app.py` |
| Monitor starten | `.venv/bin/streamlit run monitor_app.py` |
| Simulation starten | `.venv/bin/python -m simulation.bank_datenbank laufen` |
| KI-Beraterteam starten | `.venv/bin/streamlit run berater_app.py` |
| Tests laufen lassen | `.venv/bin/python -m pytest tests` |
| Beenden | `Ctrl + C` |
| Auf GitHub hochladen | `git add .` → `git commit -m "…"` → `git push` |
