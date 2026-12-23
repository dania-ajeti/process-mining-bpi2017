"""Prozess-Copilot von der Kommandozeile – z. B. für den automatischen Wochenbericht.

    .venv/bin/python -m copilot liste
    .venv/bin/python -m copilot beispiel                         # Beispielprojekte anlegen
    .venv/bin/python -m copilot lauf "Beispiel LernWerk Nachhilfe"
    .venv/bin/python -m copilot lauf "Mein Projekt" --ki --email
    .venv/bin/python -m copilot zeitplan "Mein Projekt"          # jeden Montag 7 Uhr automatisch
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import projekte
from .benachrichtigung import kennzahlen, wochenbericht, speichere_bericht, sende_email, email_bereit
from .projekte import ORDNER


def lauf(name: str, ki: bool, email: bool, echtzeit: bool) -> None:
    p = projekte.laden(name)
    print(f"Projekt: {p.name} · Daten laden …")
    df = projekte.rohdaten(p)
    log, _ = projekte.event_log(p, df)
    k = kennzahlen(p, log, echtzeit)
    text = wochenbericht(p, k)
    if ki:
        from agents.fakten import erstelle_faktenblatt
        from agents.modell import Modell
        from agents.team import BeraterTeam
        from agents.bericht import bericht_markdown
        print("KI-Beraterteam arbeitet …")
        fb = erstelle_faktenblatt(df, p.spalten_obj(), p.name, p.lifecycle_werte or None,
                                  p.ergebnis_schritte or None, p.minuten_pro_ausfuehrung, p.stundensatz_eur)
        e = BeraterTeam(Modell(p.ki_anbieter, p.ki_modell or None), fortschritt=lambda t: print("  ·", t)).starte(fb)
        ki_text = bericht_markdown(e)
        print("KI-Bericht:", speichere_bericht(p, ki_text, "ki_bericht"))
        text += "\n\n## Empfehlungen des KI-Beraterteams\n" + (e.empfehlung.get("kernaussage") or "")
        text += "".join(f"\n- {x.get('titel')}: {x.get('massnahme')}" for x in e.empfehlung.get("empfehlungen", []))
    print("Wochenbericht:", speichere_bericht(p, text))
    if email:
        if not p.email_an:
            print("Keine Empfänger-Adresse im Projekt eingetragen.")
        elif not email_bereit():
            print("E-Mail nicht eingerichtet (SMTP_SERVER, SMTP_NUTZER, SMTP_PASSWORT).")
        else:
            sende_email(p.email_an, f"Wochenbericht {p.name}", text)
            print("E-Mail gesendet an", p.email_an)
    print(f"Offen: {k['offen']} · Warnungen: {len(k['warnungen'])} · kritisch: {k['kritisch']}")


def zeitplan(name: str, ki: bool) -> None:
    """Erzeugt einen macOS-Zeitplan (launchd): jeden Montag um 7 Uhr läuft der Wochenbericht automatisch."""
    p = projekte.laden(name)
    kennung = f"de.prozesscopilot.{projekte.ordnername(name).lower()}"
    python = Path(sys.executable)
    argumente = [str(python), "-m", "copilot", "lauf", name, "--email"] + (["--ki"] if ki else [])
    plist = p.ordner / f"{kennung}.plist"
    plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{kennung}</string>
  <key>WorkingDirectory</key><string>{ORDNER}</string>
  <key>ProgramArguments</key><array>{''.join(f'<string>{a}</string>' for a in argumente)}</array>
  <key>StartCalendarInterval</key><dict><key>Weekday</key><integer>1</integer><key>Hour</key><integer>7</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>{p.ordner / 'zeitplan.log'}</string>
  <key>StandardErrorPath</key><string>{p.ordner / 'zeitplan.log'}</string>
</dict></plist>
""", encoding="utf-8")
    print(f"Zeitplan-Datei erstellt: {plist}\n\nAktivieren (einmalig):\n"
          f"  cp '{plist}' ~/Library/LaunchAgents/\n  launchctl load ~/Library/LaunchAgents/{plist.name}\n\n"
          f"Wieder ausschalten:\n  launchctl unload ~/Library/LaunchAgents/{plist.name}\n\n"
          "Hinweis: E-Mail-Variablen (SMTP_…) müssen dafür in der plist unter EnvironmentVariables stehen "
          "oder der Bericht wird nur als Datei gespeichert.")


def main():
    p = argparse.ArgumentParser(description="Prozess-Copilot")
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("liste")
    sub.add_parser("beispiel")
    l = sub.add_parser("lauf")
    l.add_argument("projekt"), l.add_argument("--ki", action="store_true"), l.add_argument("--email", action="store_true")
    l.add_argument("--datenende", action="store_true", help="Stichtag = Ende der Daten (für Beispieldaten)")
    z = sub.add_parser("zeitplan")
    z.add_argument("projekt"), z.add_argument("--ki", action="store_true")
    a = p.parse_args()
    if a.befehl == "liste":
        print("\n".join(projekte.alle()) or "Noch keine Projekte.")
    elif a.befehl == "beispiel":
        print("Angelegt:", projekte.beispiel_lernwerk().name)
        b = projekte.beispiel_bank()
        if b:
            print("Angelegt:", b.name)
    elif a.befehl == "lauf":
        lauf(a.projekt, a.ki, a.email, not a.datenende)
    elif a.befehl == "zeitplan":
        zeitplan(a.projekt, a.ki)


if __name__ == "__main__":
    main()
