"""Attrappe: ein „Modell“ ohne KI, das feste, gültige Antworten gibt.

Damit lassen sich Ablauf, Prüfung und Bericht testen – ohne Internet, ohne Kosten, ohne Ollama.
Die Inhalte sind absichtlich einfach (nur aus den Fakten zusammengesetzt).
"""
from __future__ import annotations

import json
import re


def _fakten(nachricht: str) -> list[tuple[str, str, str, bool]]:
    """(id, kategorie, text, hat_hebel) aus dem Faktenblatt-Text."""
    erg = []
    for m in re.finditer(r"^(F\d+) \[([^\]]+)\] (.*)$", nachricht, flags=re.M):
        erg.append((m.group(1), m.group(2), m.group(3), "[HEBEL:" in m.group(3)))
    return erg


def antwort(system: str, nachricht: str) -> str:
    rolle = re.search(r"ROLLE: (\w+)", system).group(1)
    f = _fakten(nachricht)
    wichtig = [x for x in f if x[1] in ("Engpass", "Wiederholung")][:3] or f[:3]
    hebel = [x for x in f if x[3]][:3]

    if rolle == "analyse":
        return json.dumps({"auffaelligkeiten": [
            {"id": f"A{i + 1}", "titel": f"{kat}: {fid}", "beschreibung": f"Siehe {fid}.",
             "fakten": [fid], "business_frage": "Was kostet das das Unternehmen?"}
            for i, (fid, kat, _, _) in enumerate(wichtig)]})
    if rolle == "ursachen":
        a_ids = re.findall(r'"id": "(A\d+)"', nachricht) or ["A1"]
        return json.dumps({"ursachen": [
            {"id": f"U{i + 1}", "zu": a, "vermutung": "Ursache noch offen (Attrappe).",
             "begruendung": f"Siehe {wichtig[min(i, len(wichtig) - 1)][0]}.",
             "fakten": [wichtig[min(i, len(wichtig) - 1)][0]], "sicherheit": "niedrig",
             "pruefschritt": "Stichprobe von 20 Fällen ansehen."} for i, a in enumerate(dict.fromkeys(a_ids))]})
    if rolle == "empfehlung":
        return json.dumps({"kernaussage": "Testlauf mit der Attrappe – Inhalte sind Platzhalter.",
                           "empfehlungen": [
            {"id": f"E{i + 1}", "titel": f"Hebel {fid} verringern", "massnahme": f"Maßnahme zu {fid}.",
             "zu_ursachen": ["U1"], "hebel_fakt": fid, "reduktion_prozent": 10,
             "begruendung_annahme": "Vorsichtige Annahme.", "umsetzung": ["Analysieren", "Testen", "Einführen"],
             "risiko": "Gering."} for i, (fid, _, _, _) in enumerate(hebel)]})
    if rolle == "kontrolle":
        return json.dumps({"urteil": "ok", "bewertung": "Attrappe: keine inhaltliche Prüfung.", "kritik": []})
    raise ValueError(rolle)
