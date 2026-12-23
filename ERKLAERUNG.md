# Prozess-Copilot – die vollständige Erklärung

> Diese Datei erklärt für Nutzerinnen und Nutzer, was der Prozess-Copilot ist, wie jeder Teil funktioniert,
> wie man ihn an einem Beispiel ausprobiert und wie man ihn in einem Unternehmen einsetzt.
> Empfehlung: Teil 1 bis 3 lesen, dann Teil 4 am Rechner mitklicken.

**Inhalt**
1. [Was ist der Prozess-Copilot?](#1-was-ist-der-prozess-copilot)
2. [Die wichtigsten Begriffe](#2-die-wichtigsten-begriffe)
3. [Wie das Tool aufgebaut ist](#3-wie-das-tool-aufgebaut-ist)
4. [Beispiel zum Mitmachen: Nachhilfe-Institut „LernWerk“](#4-beispiel-zum-mitmachen-nachhilfe-institut-lernwerk)
5. [Wie die einzelnen Teile funktionieren (mit Code)](#5-wie-die-einzelnen-teile-funktionieren-mit-code)
6. [Einsatz in einer echten Firma – Schritt für Schritt](#6-einsatz-in-einer-echten-firma--schritt-für-schritt)
7. [Kosten, Datenschutz, Lizenz – ehrlich](#7-kosten-datenschutz-lizenz--ehrlich)

---

## 1. Was ist der Prozess-Copilot?

Fast jede Firma speichert in ihren Programmen, **wann was passiert ist**: Termin gebucht, Rechnung
erstellt, Antrag geprüft. Der Prozess-Copilot liest diese Zeitstempel und beantwortet damit fünf Fragen:

| Frage | Bereich im Tool | Braucht KI? |
|---|---|---|
| Wie läuft unser Ablauf **wirklich** – und wo hakt es? | 📊 Analyse | nein |
| Welche Fälle hängen **gerade jetzt** fest? | 🚨 Monitor | nein |
| Wie viel Arbeit kommt in den **nächsten Wochen**? | 🔮 Prognose | nein |
| **Warum** hakt es, und was sollten wir **ändern**? | 🤖 KI-Beraterteam | ja (lokal, kostenlos) |
| Wie erfährt die Chefin das **ohne** das Tool zu öffnen? | 📨 Berichte (Wochenbericht per E-Mail) | nein |

```
  Firmen-Programm (Datenbank oder Export)
            │   SQL-Abfrage oder CSV-Datei
            ▼
     Event Log: Fall · Schritt · Zeit (· Mitarbeiter)
            │
   ┌────────┼──────────┬────────────┬───────────────┐
   ▼        ▼          ▼            ▼               ▼
Analyse  Monitor   Prognose   Faktenblatt ──► 4 KI-Agenten
                                                  │
            Wochenbericht ◄───────────────────────┘
            (Datei / E-Mail, automatisch jeden Montag)
```

**Wichtigste Designentscheidung:** Alle Zahlen rechnet **Python**. Die KI bekommt nur fertige Kennzahlen
und darf sie interpretieren – sie rechnet nichts und sieht keine Rohdaten. Dadurch kann sie keine Zahlen
erfinden, und Firmendaten bleiben geschützt.

---

## 2. Die wichtigsten Begriffe

| Begriff | Bedeutung | Beispiel Nachhilfe |
|---|---|---|
| **Event Log** | Tabelle: jede Zeile = ein Ereignis | 9.758 Zeilen |
| **Fall** (Case) | Ein Vorgang, der von Anfang bis Ende läuft | ein Nachhilfe-Termin, z. B. `T10014` |
| **Schritt** (Activity) | Was passiert ist | „Eingecheckt“, „Abgerechnet“ |
| **Zeitstempel** | Wann es passiert ist | 03.09.2026 17:00 |
| **Ressource** | Wer es gemacht hat | „Frau Schulz“, „Büro“, „System“ |
| **Variante** | Eine bestimmte Reihenfolge von Schritten | Gebucht → Erinnert → Eingecheckt → … |
| **Durchlaufzeit** | Erster bis letzter Schritt eines Falls | Median 21,8 Tage |
| **Engpass** | Übergang, an dem insgesamt am meisten Zeit vergeht (Häufigkeit × Wartezeit) | „Stunden bestätigt → Abgerechnet“ |
| **Frist / Automatik** | Wartezeit, die fast immer gleich lang ist → Regel, kein langsamer Mensch | Erinnerung immer 1 Tag vorher |
| **Sonderschritt** | Schritt, der nur in einem Teil der Fälle vorkommt – oft Nacharbeit | „Check-out nachgetragen“ (9,6 %) |
| **End-Schritt** | Danach ist ein Fall fertig | „Abgerechnet“, „Termin abgesagt“ |
| **Median** | Mittlerer Wert – die Hälfte liegt darunter. Robuster als der Durchschnitt | |
| **Quantil 90 %** | 90 % der Werte liegen darunter – Grundlage für Warnungen | |

**Kurz gesagt:** *Process Mining rekonstruiert aus den Datenspuren der IT-Systeme, wie ein Prozess
tatsächlich abläuft – nicht wie er auf dem Papier aussieht.*

---

## 3. Wie das Tool aufgebaut ist

### Ordner und Dateien

| Datei / Ordner | Aufgabe | Wichtigste Funktionen |
|---|---|---|
| `pmtool/core.py` | **Analyse-Kern**: funktioniert für jeden Event Log | `vorbereiten`, `fall_tabelle`, `varianten`, `kanten`, `engpaesse`, `schleifen`, `schritt_je_ressource` |
| `pmtool/erkenntnisse.py` | **Tiefere Erkenntnisse** | `fall_ergebnis`, `fristen`, `gleichzeitige_schritte`, `fall_merkmale`, `merkmal_vergleich` |
| `pmtool/live.py` | **Überwachung** offener Fälle | `fall_status`, `wartezeit_profil`, `warnungen` |
| `pmtool/datenbank.py` | Firmendatenbank **nur lesend** anbinden | `lade_aus_datenbank` (erlaubt nur SELECT) |
| `agents/fakten.py` | **Faktenblatt** für die KI (F01, F02 …) | `erstelle_faktenblatt` |
| `agents/modell.py` | Verbindung zur KI (Ollama, Claude, …) | `Modell.chat` |
| `agents/prompts.py` | **Anweisungen** an die 4 Agenten (hier Verhalten anpassen) | `ANALYSE`, `URSACHEN`, `EMPFEHLUNG`, `KONTROLLE` |
| `agents/pruefung.py` | Prüft KI-Antworten **mit Code**; rechnet Ersparnis | `pruefe`, `ersparnis` |
| `agents/team.py` | **Orchestrator**: Reihenfolge, Kontrolle, Überarbeitung | `BeraterTeam.starte` |
| `agents/bericht.py` | Bericht (Markdown) + Protokoll (JSON) | `bericht_markdown` |
| `copilot/projekte.py` | **Projekte** (eine Firma = ein Projekt), Beispielprojekte | `Projekt`, `speichern`, `laden`, `rohdaten` |
| `copilot/prognose.py` | **Prognose** neue/abgeschlossene Fälle | `wochenreihe`, `vorhersage`, `backtest` |
| `copilot/benachrichtigung.py` | **Wochenbericht** + E-Mail | `kennzahlen`, `wochenbericht`, `sende_email` |
| `copilot/__main__.py` | Kommandozeile + **Zeitplan** (jeden Montag automatisch) | `lauf`, `zeitplan` |
| `copilot/oberflaeche.py` | Die Seiten der Web-Oberfläche | `seite_analyse`, `seite_monitor`, … |
| `copilot_app.py` | **Startdatei** der Oberfläche (Navigation, Login) | |
| `simulation/nachhilfe_institut.py` | Erfundene Beispielfirma „LernWerk“ mit App-Datenbank | `erstellen`, `SQL_EVENTLOG` |
| `tests/` | 30 automatische Tests | `pytest` |
| `arbeitsbereich/` | Projekte und Berichte (**nicht** auf GitHub) | |

Die älteren Einzel-Apps (`app.py`, `monitor_app.py`, `berater_app.py`) funktionieren weiter – der Copilot
fasst alles zusammen.

### Der Weg der Daten

```
projekt.json ──► rohdaten() ──► vorbereiten() ──► log (fall, schritt, zeit, ressource)
 (Einstellungen)   (Datei/SQL)    (einheitlich)        │
                                                       ├─► Analyse-Funktionen ──► Tabellen & Grafiken
                                                       ├─► fall_status + warnungen ──► Monitor
                                                       ├─► wochenreihe + vorhersage ──► Prognose
                                                       └─► erstelle_faktenblatt ──► Agenten ──► Bericht
```

---

## 4. Beispiel zum Mitmachen: Nachhilfe-Institut „LernWerk“

**Die Firma (erfunden):** „LernWerk Nachhilfe“, 8 Lehrkräfte, Termine ab 14 Uhr. Die Nachhilfe-App speichert
alles in **6 Tabellen** – genau wie eine echte Firmensoftware:

| Tabelle | Inhalt |
|---|---|
| `termine` | Wer, wann, welches Fach, Klassenstufe, Vorlauf, gebucht am, abgesagt am, Status |
| `erinnerungen` | Wann die Erinnerung verschickt wurde |
| `checkins` | Eingecheckt am, ausgecheckt am (**leer, wenn vergessen**), nachgetragen am |
| `stunden` | Stunden bestätigt am, korrigiert am |
| `abrechnungen` | Abgerechnet am (einmal im Monat) |
| `lehrkraefte` | Namen |

In die Simulation sind **drei Probleme eingebaut** – das Tool soll sie finden, ohne dass wir es ihm sagen:
1. Zwei Lehrkräfte vergessen oft den Check-out → das Büro muss nachtragen und Stunden korrigieren.
2. Abgerechnet wird nur einmal im Monat → spät bestätigte Stunden rutschen in den Folgemonat.
3. Sehr kurzfristig gebuchte Termine haben mehr „Nicht erschienen“.

### Schritt 1 – Starten

```bash
cd ~/GitHub-Projekte/process-mining-bpi2017
.venv/bin/streamlit run copilot_app.py
```
Im Browser auf **„📚 Beispiel LernWerk Nachhilfe anlegen“** klicken. Das erzeugt die App-Datenbank
`data/beispiele/lernwerk_app.db` (Stichtag 18.12.2026, 17:30) und ein Projekt, das sie per SQL ausliest.

### Schritt 2 – Wie kommen die Daten ins Tool? (⚙️ Projekt einrichten → „Aktuelles Projekt bearbeiten“)

Quelle ist **Datenbank**, und die SQL-Abfrage macht aus jeder Zeitspalte einen Schritt:

```sql
SELECT t.id AS fall, 'Termin gebucht' AS schritt, t.gebucht_am AS zeit, 'Sekretariat' AS ressource, …
FROM termine t
UNION ALL
SELECT c.termin_id, 'Eingecheckt', c.eingecheckt_am, l.name, …
FROM checkins c JOIN termine t ON t.id = c.termin_id JOIN lehrkraefte l ON l.id = t.lehrkraft_id
UNION ALL
SELECT c.termin_id, 'Check-out nachgetragen', c.nachgetragen_am, 'Büro', …
FROM checkins c JOIN termine t ON t.id = c.termin_id WHERE c.nachgetragen_am IS NOT NULL
…
```

| SQL-Teil | Bedeutung |
|---|---|
| `t.id AS fall` | Die Termin-Nummer ist der Fall |
| `'Eingecheckt' AS schritt` | Fester Text = Name des Schritts |
| `c.eingecheckt_am AS zeit` | Die Zeitspalte wird zum Zeitstempel |
| `UNION ALL` | Hängt alle Teil-Abfragen untereinander → ein langer Event Log |
| `WHERE … IS NOT NULL` | Nur Ereignisse, die wirklich passiert sind |
| `JOIN lehrkraefte` | Holt den Namen der Lehrkraft dazu |

**Das ist die wichtigste Fähigkeit für den Einsatz in Firmen:** herausfinden, in welchen Tabellen die
Zeitstempel stehen, und sie so zusammenbauen. Dafür reichen SQL-Grundkenntnisse.

### Schritt 3 – 🏠 Übersicht

| Kennzahl | Wert | Bedeutung |
|---|---|---|
| Fälle | 1.757 | Termine seit Januar |
| Offen | 174 | noch nicht abgerechnet/abgesagt |
| Warnungen | 5 (3 kritisch) | Fälle, die länger warten als üblich |
| Durchlaufzeit (Median) | 21,8 Tage | von Buchung bis Abrechnung |
| Neue Fälle nächste Woche | ≈ 58 | Prognose |

> Wird das Beispiel kurz nach dem 18.12. geöffnet, nimmt das Tool die echte Uhrzeit als „jetzt“ –
> dann gibt es mehr Warnungen. Ab dem 22.12. nimmt es automatisch das Ende der Daten.

### Schritt 4 – 📊 Analyse

**🗺️ Prozesslandkarte:** Der Standardweg ist *Gebucht → Erinnerung → Eingecheckt → Ausgecheckt →
Stunden bestätigt → Abgerechnet* – das sind **68,2 %** aller Termine (Reiter 🔀 Varianten).

**🔀 Varianten** – die dritthäufigste ist das Problem:

| Variante | Anteil | Dauer (Median) |
|---|---|---|
| Standardweg | 68,2 % | 23,9 Tage |
| … → Eingecheckt → **Check-out nachgetragen → Stunden korrigiert** → Bestätigt → Abgerechnet | 5,2 % | **30,9 Tage** |

→ Vergessener Check-out = **7 Tage später** abgerechnet = Lehrkraft bekommt ihr Geld später.

**🚧 Engpässe & Fristen:**

| Übergang | Median | Deutung |
|---|---|---|
| Stunden bestätigt → Abgerechnet | 16,7 Tage | Monatsabrechnung – Stunden warten bis zum Monatsende |
| Termin gebucht → Erinnerung gesendet | 4,1 Tage | normal (Termin liegt in der Zukunft) |
| Erinnerung → Eingecheckt | 1,0 Tage | **Frist/Automatik**: Erinnerung immer 1 Tag vorher |

Die Fristen-Erkennung verhindert hier eine Fehldeutung: „Erinnerung → Eingecheckt dauert 1 Tag“ ist kein
Problem, sondern eine Regel.

**🔁 Nacharbeit & Kosten – Sonderschritte:**

| Schritt | Anteil Fälle | Bedeutung |
|---|---|---|
| Check-out nachgetragen | 9,6 % | Büro muss nachtragen |
| Stunden korrigiert | 6,1 % | zusätzliche Korrektur |

**👥 Mitarbeiter** – Schritt „Check-out nachgetragen“ auswählen:

| Lehrkraft | Anteil ihrer Termine mit Nachtrag |
|---|---|
| Frau Schulz | **27,4 %** |
| Herr Hoffmann | **24,4 %** |
| alle anderen | 2,8–6,8 % |

→ Ursache gefunden. **Wichtig:** Das ist ein Hinweis für Schulung oder Technik (z. B. Erinnerung zum
Auschecken in der App), **keine** Bewertung von Personen. So sollte es auch gegenüber der Firma formuliert werden.

**🎯 Ergebnisse & Merkmale** – Merkmal `vorlauf_tage`:

| Vorlauf | Nicht erschienen |
|---|---|
| 0 Tage (am selben Tag gebucht) | **14,6 %** |
| 1 Tag | 11,3 % |
| ab 2 Tagen | 0,8–3,8 % |

→ Kurzfristige Termine bekommen keine Erinnerung (die kommt 1 Tag vorher) – und werden öfter vergessen.

### Schritt 5 – 🚨 Monitor

„Echte Uhrzeit“ ausschalten (Stand = Ende der Daten). Die kritischen Warnungen:

| Fall | Steht bei | Wartet seit | Üblich | Zuletzt |
|---|---|---|---|---|
| T11630 | Eingecheckt | 11,1 Tage | ~1 Stunde | Frau Schulz |
| T11702 | Eingecheckt | 3,1 Tage | ~1 Stunde | Frau Schulz |
| T11705 | Eingecheckt | 2,0 Tage | ~1 Stunde | Herr Hoffmann |

**Wie die Grenze entsteht:** Das Tool schaut, wie lange es in der Vergangenheit nach „Eingecheckt“ bis zum
nächsten Schritt gedauert hat. 90 % aller Fälle waren nach ~24 Stunden weiter. Wer länger wartet, bekommt
eine Warnung; ab doppelter Grenze „Kritisch“. → Das Büro sieht **sofort**, wo ein Check-out fehlt – nicht
erst bei der Abrechnung.

**Grenze des Tools:** Zwei „Achtung“-Warnungen betreffen Termine, die 14 Tage im Voraus gebucht wurden – das
Tool kennt das geplante Datum nicht. Mit dem Regler „Empfindlichkeit“ lässt sich das abschwächen.

### Schritt 6 – 🔮 Prognose

| | Wert |
|---|---|
| Methode | **Trend** (Rückblick-Fehler ±8,2 statt ±10,3 Fälle/Woche beim Durchschnitt) |
| Neue Termine nächste Woche | ≈ 58 |
| In 8 Wochen zusammen | ≈ 505 |

**Ehrlich lesen:** Nächste Woche sind Weihnachtsferien – das weiß das Modell nicht. Hier ist mit
gesundem Menschenverstand zu korrigieren (→ Übung 3 in Teil 9: Ferienkalender einbauen).

Im Reiter „Verlauf“ beim Monitor sieht man außerdem: Abgeschlossen wird in **Zacken** (z. B. 160 Fälle in der
Woche ab 02.11., davor/danach fast null) – das ist die Monatsabrechnung.

### Schritt 7 – 🤖 KI-Beraterteam

1. Ollama-App öffnen (einmalig vorher: `ollama pull qwen2.5:7b`).
2. Faktenblatt aufklappen – das ist **alles**, was die KI sieht. Beim LernWerk z. B.:
   - `F08 [Engpass] Stunden bestätigt → Abgerechnet: 1.434-mal, Median 16,7 Tage …`
   - `F13 [Sonderschritt] „Check-out nachgetragen“ kommt in 9,6 % der Fälle vor … Deutlich häufiger in
     Fällen von „Frau Schulz“ (27,4 %) …`
   - `F16 [Merkmal] Nach „vorlauf_tage“ … 0: … Nicht erschienen 14,6 % …`
3. **Beraterteam starten.** Lokal dauert das ca. 2–6 Minuten.

So sollte ein guter Bericht ungefähr aussehen (**von Hand geschriebenes Beispiel**, keine echte KI-Ausgabe):

| Agent | Beispiel-Ergebnis |
|---|---|
| Analyse | A1 Vergessene Check-outs (F13, F14) · A2 Monatsabrechnung verzögert (F08) · A3 Ausfälle bei kurzfristigen Terminen (F16) |
| Ursachen | U1 Fehlende Erinnerung zum Auschecken, gehäuft bei zwei Lehrkräften – Sicherheit mittel – Prüfschritt: mit beiden sprechen, App-Ablauf ansehen |
| Empfehlung | E1 Automatische Push-Erinnerung 10 Min. nach Terminende (Hebel F13, −50 %) · E2 Abrechnung alle zwei Wochen (Hebel F08, −30 %) · E3 SMS-Bestätigung bei Buchung am selben Tag |
| Kontrolle | „ok“ – oder „überarbeiten“, wenn z. B. eine Zahl nicht im Faktenblatt steht |

Die Euro-Beträge rechnet danach **Python** aus (z. B. 46 Stunden × 50 % × 25 €/h). Im Reiter
„Ablauf der Agenten“ ist jede einzelne Antwort zu sehen – das ist die Nachvollziehbarkeit, die Firmen wollen.

### Schritt 8 – 📨 Berichte

**„Wochenbericht jetzt erstellen“** – das kommt heraus (gekürzt):

```
# Wochenbericht: Beispiel LernWerk Nachhilfe
- Offene Fälle: 174
- Warnungen: 5 (davon kritisch: 3)
- Prognose neue Fälle nächste Woche: ca. 58 (Spanne 42–75)
## Dringendste Fälle
- Kritisch: Fall T11630 steht seit 11,1 Tagen bei „Eingecheckt“ (Frau Schulz)
…
```

Automatisch jeden Montag 7 Uhr: siehe Teil 6, Schritt 8.

---

## 5. Wie die einzelnen Teile funktionieren (mit Code)

### 5.1 Jeder Datensatz wird gleich gemacht – `vorbereiten` (core.py)

```python
neu = pd.DataFrame({
    "fall": daten[sp.fall].astype(str),                                # Fallnummer immer als Text
    "schritt": daten[sp.schritt].astype(str),
    "zeit": pd.to_datetime(daten[sp.zeit], errors="coerce", utc=True), # Text → Zeitpunkt, Kaputtes → leer
})
unbrauchbar = … | neu["zeit"].isna()          # Zeilen ohne Fall/Schritt/Zeit
neu = neu[~unbrauchbar].sort_values(["fall", "zeit"])                 # je Fall chronologisch
```
**Warum wichtig:** Egal ob Bank, Praxis oder Nachhilfe – danach heißen die Spalten immer gleich. Alle
anderen Funktionen funktionieren deshalb für **jede** Firma. Das ist der Grund, warum es ein *Tool* ist
und nicht nur eine Analyse.

### 5.2 Übergänge und Wartezeiten – `kanten` (core.py)

```python
nach = log.groupby("fall")["schritt"].shift(-1)       # der nächste Schritt im selben Fall
zeit_nach = log.groupby("fall")["zeit"].shift(-1)     # wann der nächste Schritt war
warte_h = (zeit_nach - log["zeit"]).dt.total_seconds() / 3600
```
`shift(-1)` schiebt die Spalte um eine Zeile nach oben – so steht neben jedem Schritt sein Nachfolger.
`groupby("fall")` sorgt dafür, dass nicht über Fallgrenzen hinweg verschoben wird. Danach wird je
Paar „von → nach“ gezählt (Anzahl, Median, Summe). **Engpass** = größte *Summe* der Wartezeit, weil ein
seltener, langer Übergang weniger kostet als ein häufiger, mittellanger.

### 5.3 Fristen erkennen – `fristen` (erkenntnisse.py)

```python
median = grp["warte_h"].median()
nah = grp["warte_h"].between(median * 0.95, median * 1.05)   # ±5 % um den Median
if nah.mean() >= 0.6:   # mindestens 60 % liegen fast genau gleich → Frist oder Automatik
```
Menschen arbeiten nie genau gleich schnell. Wenn 86 % der Fälle nach **genau** 30,7 Tagen storniert werden
(Bank-Beispiel), ist das eine Regel im System. Diese Erkennung schützt vor falschen Empfehlungen.

### 5.4 Warnungen – `wartezeit_profil` + `warnungen` (live.py)

1. Aus der Vergangenheit lernen: nach Schritt X dauert es bis zum nächsten Schritt im **90-%-Quantil** Y Stunden.
2. Für jeden offenen Fall: Wie lange steht er schon beim letzten Schritt?
3. Länger als Y (× Empfindlichkeit, mindestens 24 h) → „Achtung“, mehr als doppelt → „Kritisch“.

Vorteil: **keine** festen Regeln nötig – die Grenzen passen sich jeder Firma automatisch an.

### 5.5 Prognose – `vorhersage` + `backtest` (prognose.py)

```python
fehler = backtest(werte)                       # beide Methoden auf den letzten Wochen testen
methode = min(fehler, key=fehler.get)          # die mit dem kleineren Fehler gewinnt
```
Zwei einfache Methoden (Durchschnitt der letzten 4 Wochen, Trendgerade über bis zu 26 Wochen). Der
**Backtest** tut so, als kenne er die letzten Wochen nicht, und prüft, welche Methode sie besser vorhergesagt
hätte. Die Spanne (80 %) kommt aus der Schwankung der letzten 12 Wochen. Bewusst **keine** Blackbox – jede Zahl
ist erklärbar.

### 5.6 Das KI-Beraterteam – `BeraterTeam.starte` (team.py)

```python
for stufe in ["analyse", "ursachen", "empfehlung"]:
    erg[stufe] = self._agent(stufe, nachricht)            # jeder Agent bekommt Faktenblatt + Vorarbeit
erg["befunde"] = pruefe(fb, …)                             # Code prüft: Fakten-IDs, Zahlen, Bezüge
erg["ersparnis"] = ersparnis(fb, erg["empfehlung"])        # Euro rechnet Python, nicht die KI
erg["kontrolle"] = self._agent("kontrolle", …)             # Qualitätssicherung
if urteil == "ueberarbeiten" or fehler:                    # max. 2 Überarbeitungsrunden
    … ab der ersten betroffenen Stufe neu, mit der Kritik als Hinweis
```
**Wie die Zahlenprüfung funktioniert** (`pruefung.py`): Alle Zahlen in den Texten der Agenten werden
herausgesucht (`8.034`, `30,7` …) und mit allen Zahlen im Faktenblatt verglichen (±3 % Toleranz). Steht eine
Zahl nirgends im Faktenblatt → Fehler → Agent muss überarbeiten.

**Wie die KI angesprochen wird** (`modell.py`): Ein einfacher HTTP-Aufruf an Ollama auf dem eigenen Rechner
(`http://localhost:11434/api/chat`) mit Anweisung + Nachricht; Antwort im JSON-Format. Für Claude derselbe
Aufbau an eine andere Adresse. Darum lässt sich das Modell mit **einer Einstellung** austauschen.

### 5.7 Projekte – `Projekt` (projekte.py)

Ein Projekt ist eine kleine JSON-Datei mit allen Einstellungen. Passwörter stehen **nie** darin:
`db_url = "env:PM_DB_URL"` bedeutet „nimm die Verbindung aus der Umgebungsvariable PM_DB_URL“.

---

## 6. Einsatz in einer echten Firma – Schritt für Schritt

| # | Schritt | Was zu tun ist | Dauer |
|---|---|---|---|
| 1 | **Erstgespräch** | Ablauf erklären lassen, Problem verstehen („Wo verliert ihr Zeit?“) | 1 h |
| 2 | **Erlaubnis & Datenschutz** | Schriftlich klären: welche Daten, wofür, wer sieht was; bei Gesundheitsdaten besonders vorsichtig (siehe Teil 7) | – |
| 3 | **Datenquelle finden** | Welches Programm? Gibt es einen **Export** (CSV/Excel) oder einen **Lesezugang** zur Datenbank? | 1–2 h |
| 4 | **Event Log bauen** | Tabelle „Zeitspalte → Schritt“ aufschreiben, dann SQL mit `UNION ALL` (wie in Teil 4) | 2–4 h |
| 5 | **Installieren** | Auf einem Rechner **der Firma** (siehe unten) | 30 min |
| 6 | **Projekt einrichten** | ⚙️ Spalten, End-Schritte, Ergebnis-Schritte, Kosten | 15 min |
| 7 | **Ergebnisse besprechen** | Analyse + KI-Bericht gemeinsam durchgehen, Maßnahmen festlegen | 1–2 h |
| 8 | **Automatisieren** | Wochenbericht jeden Montag per E-Mail | 15 min |
| 9 | **Wirkung messen** | Nach 4–8 Wochen: Kennzahlen vorher/nachher vergleichen → Wirkung belegen | 1 h |

### Schritt 4 im Detail – vom Firmenprogramm zum Event Log

| Zeitspalte in der Firma | wird zu Schritt |
|---|---|
| `auftraege.bestellt_am` | „Bestellt“ |
| `auftraege.bezahlt_am` | „Bezahlt“ |
| `versand.versendet_am` | „Versendet“ |
| `retouren.eingang_am` | „Retoure eingegangen“ |

```sql
SELECT auftrag_id AS fall, 'Bestellt' AS schritt, bestellt_am AS zeit FROM auftraege
UNION ALL SELECT auftrag_id, 'Bezahlt', bezahlt_am FROM auftraege WHERE bezahlt_am IS NOT NULL
UNION ALL SELECT auftrag_id, 'Versendet', versendet_am FROM versand
UNION ALL SELECT auftrag_id, 'Retoure eingegangen', eingang_am FROM retouren
```
Kein Datenbank-Zugang? Dann reicht ein Excel-Export mit denselben drei Spalten.

### Schritt 5 im Detail – Installation auf einem Firmenrechner (Mac)

```bash
git clone https://github.com/dania-ajeti/process-mining-copilot.git
cd process-mining-copilot
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# KI (optional, kostenlos): Ollama von ollama.com installieren, dann:
ollama pull qwen2.5:7b
# Datenbank-Verbindung (falls genutzt) – Passwort nur hier, nie in Dateien:
export PM_DB_URL="postgresql+psycopg2://lesenutzer:PASSWORT@server:5432/firma"
.venv/bin/streamlit run copilot_app.py
```
Mit Passwortschutz der Oberfläche: `COPILOT_PASSWORT="…" .venv/bin/streamlit run copilot_app.py`.

| Rechner der Firma | Was geht |
|---|---|
| Mac mit Apple-Chip, 16 GB | alles, inkl. KI (`qwen2.5:7b`) |
| Mac/PC mit 8 GB | alles; KI mit kleinem Modell `qwen2.5:3b` (schwächer) |
| alter Rechner | Analyse, Monitor, Prognose, Wochenbericht – **ohne** KI |

### Schritt 8 im Detail – Wochenbericht automatisch

1. **E-Mail einrichten** (kostenlos über ein bestehendes Konto, z. B. iCloud):
   ```bash
   export SMTP_SERVER="smtp.mail.me.com" SMTP_PORT=587
   export SMTP_NUTZER="adresse@icloud.com" SMTP_PASSWORT="app-spezifisches-passwort"
   ```
   (App-spezifisches Passwort bei iCloud: appleid.apple.com → Anmeldung und Sicherheit.)
2. Im Projekt unter ⚙️ die Empfänger-Adresse eintragen.
3. Testen: `.venv/bin/python -m copilot lauf "Projektname" --email`
4. Zeitplan erzeugen: `.venv/bin/python -m copilot zeitplan "Projektname"` → zeigt die zwei Befehle zum
   Aktivieren. Ab dann läuft der Bericht jeden Montag um 7 Uhr (Rechner muss an sein).
   Die SMTP-Variablen müssen dafür in der erzeugten `.plist`-Datei unter `EnvironmentVariables` stehen.

---

## 7. Kosten, Datenschutz, Lizenz – ehrlich

**Kosten: 0 €.** Python, alle Bibliotheken und Ollama sind kostenlos; die KI läuft auf dem Rechner der Firma.
Kosten entstehen nur, wenn ihr freiwillig Claude o. Ä. für „volle Leistung“ nutzt (wenige Cent pro Bericht).

**Datenschutz** (keine Rechtsberatung – im Zweifel die bzw. den Datenschutzbeauftragten fragen):
- Das Tool läuft **auf dem Rechner der Firma**; Daten verlassen ihn nicht (mit Ollama auch nicht für die KI).
- Werden Firmendaten auf einem fremden Rechner verarbeitet (z. B. von externen Beratern), braucht es meist einen
  Auftragsverarbeitungsvertrag (AVV). Einfacher: das Tool direkt bei der Firma installieren und keine Daten mitnehmen.
- **Arztpraxen = Gesundheitsdaten** (besonders geschützt). Dort nur mit ausdrücklicher Freigabe und am besten
  nur mit pseudonymisierten Fallnummern arbeiten.
- Mitarbeiter-Auswertungen nur mit Zustimmung (Betriebsrat, falls vorhanden) und nie zur Leistungsbewertung.
- Datenbank-Zugang **nur lesend**; das Tool erlaubt technisch nur `SELECT`.

**Lizenz:** `pm4py` steht unter AGPL. Solange der Code öffentlich ist, ist das in Ordnung. Für ein
geschlossenes, kostenpflichtiges Produkt gilt: pm4py wird nur zum Einlesen von XES-Dateien gebraucht
und ließe sich ersetzen.

**Grenzen des Tools:**
- Es sieht nur, was im System gespeichert ist – Telefonate, Papierzettel, Absprachen fehlen.
- Zusammenhänge sind keine Beweise (deshalb gibt der Ursachen-Agent einen *Prüfschritt* an).
- Kleine lokale KI-Modelle machen mehr Fehler als große – deshalb Kontroll-Agent und Code-Prüfung.
- Die Prognose kennt keine Ferien/Feiertage.
