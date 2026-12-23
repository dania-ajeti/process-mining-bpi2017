"""Wochenbericht erstellen und (optional) per E-Mail verschicken – kostenlos über das eigene E-Mail-Konto.

E-Mail-Einstellungen als Umgebungsvariablen (nie in den Code):
    SMTP_SERVER   z. B. smtp.mail.me.com (iCloud) oder smtp.gmx.net
    SMTP_PORT     587
    SMTP_NUTZER   Absender-Adresse
    SMTP_PASSWORT App-spezifisches Passwort (bei iCloud unter appleid.apple.com erstellen)
Ohne diese Variablen wird der Bericht nur als Datei gespeichert.
"""
from __future__ import annotations

import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

import pandas as pd

from agents.fakten import de
from pmtool import fall_tabelle, kanten, engpaesse, steckbrief
from pmtool.live import fall_status, wartezeit_profil, warnungen

from .projekte import Projekt
from .prognose import wochenreihe, prognose_tabelle


def stichtag(log: pd.DataFrame, echtzeit: bool) -> pd.Timestamp:
    """„Jetzt“ für die Überwachung: die echte Uhrzeit oder – bei alten Beispieldaten – das Ende der Daten."""
    if echtzeit:
        # Zeiten ohne Zeitzone (typisch für Firmen-Datenbanken) werden beim Einlesen als UTC markiert,
        # sind aber Ortszeit – deshalb hier die Uhrzeit der eigenen Uhr mit derselben Markierung.
        return pd.Timestamp.now().tz_localize(log["zeit"].dt.tz)
    return log["zeit"].max()


def kennzahlen(p: Projekt, log: pd.DataFrame, echtzeit: bool = True) -> dict:
    """Alles, was in Übersicht und Wochenbericht steht – an einer Stelle berechnet."""
    jetzt = stichtag(log, echtzeit)
    faelle = fall_tabelle(log)
    status = fall_status(log, p.end_schritte, jetzt)
    w = warnungen(status, wartezeit_profil(log))
    erg = {
        "jetzt": jetzt, "steckbrief": steckbrief(log),
        "durchlauf_median": float(faelle["dauer_tage"].median()),
        "offen": int(status["offen"].sum()), "warnungen": w,
        "kritisch": int((w["stufe"] == "Kritisch").sum()) if not w.empty else 0,
        "engpaesse": engpaesse(kanten(log), 3, min_anzahl=5),
    }
    try:
        tab, neu, _ = prognose_tabelle(wochenreihe(log, p.end_schritte), 4)
        erg["prognose"], erg["prognose_info"] = tab, neu
    except ValueError:
        erg["prognose"], erg["prognose_info"] = None, None
    return erg


def wochenbericht(p: Projekt, k: dict) -> str:
    """Kurzer Bericht für die Geschäftsführung (Markdown/Text)."""
    z = [f"# Wochenbericht: {p.name}", f"Stand: {k['jetzt']:%d.%m.%Y %H:%M}", ""]
    z += ["## Auf einen Blick",
          f"- Offene Fälle: **{de(k['offen'])}**",
          f"- Warnungen: **{de(len(k['warnungen']))}** (davon kritisch: {de(k['kritisch'])})",
          f"- Durchlaufzeit im Median: {de(k['durchlauf_median'], 1)} Tage"]
    if k["prognose"] is not None:
        t = k["prognose"]
        z.append(f"- Prognose neue Fälle nächste Woche: ca. {de(t['neu_erwartet'].iloc[0])} "
                 f"(Spanne {de(t['neu_unten'].iloc[0])}–{de(t['neu_oben'].iloc[0])})")
        trend = t["rueckstand_veraenderung"].iloc[-1]
        z.append(f"- Rückstand in 4 Wochen: {'+' if trend >= 0 else ''}{de(trend)} Fälle gegenüber heute")
    z += ["", "## Dringendste Fälle"]
    if k["warnungen"].empty:
        z.append("Keine – alles im üblichen Rahmen. ✅")
    else:
        for _, r in k["warnungen"].head(10).iterrows():
            z.append(f"- {r['stufe']}: Fall {r['fall']} steht seit {de(r['wartet_seit_h'] / 24, 1)} Tagen bei „{r['letzter_schritt']}“"
                     + (f" ({r['letzte_ressource']})" if "letzte_ressource" in r and pd.notna(r.get("letzte_ressource")) else ""))
    z += ["", "## Größte Engpässe (gesamt)"]
    for _, r in k["engpaesse"].iterrows():
        z.append(f"- {r['von']} → {r['nach']}: {de(r['anzahl'])}-mal, Median {de(r['warte_median_h'] / 24, 1)} Tage")
    z += ["", "_Automatisch erstellt mit dem Prozess-Copilot._"]
    return "\n".join(z)


def speichere_bericht(p: Projekt, text: str, art: str = "wochenbericht") -> str:
    ziel = p.berichte / f"{art}_{datetime.now():%Y-%m-%d_%H%M}.md"
    ziel.write_text(text, encoding="utf-8")
    return str(ziel)


def email_bereit() -> bool:
    return all(os.getenv(v) for v in ("SMTP_SERVER", "SMTP_NUTZER", "SMTP_PASSWORT"))


def sende_email(an: str, betreff: str, text: str) -> None:
    if not email_bereit():
        raise RuntimeError("E-Mail nicht eingerichtet: SMTP_SERVER, SMTP_NUTZER und SMTP_PASSWORT setzen.")
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = os.environ["SMTP_NUTZER"], an, betreff
    m.set_content(text)
    with smtplib.SMTP(os.environ["SMTP_SERVER"], int(os.getenv("SMTP_PORT", "587")), timeout=30) as s:
        s.starttls()
        s.login(os.environ["SMTP_NUTZER"], os.environ["SMTP_PASSWORT"])
        s.send_message(m)
