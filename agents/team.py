"""Orchestrator: lässt die vier Agenten nacheinander arbeiten – mit Qualitätskontrolle und Überarbeitung.

    Faktenblatt (Python) → Analyse → Ursachen → Empfehlung → Prüfung (Code) → Kontrolle (KI)
                                  ↑__________ bei Kritik überarbeiten (max. 2 Runden) __________|
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Callable

from . import prompts
from .fakten import Faktenblatt
from .modell import Modell, lies_json
from .pruefung import pruefe, ersparnis

STUFEN = ["analyse", "ursachen", "empfehlung"]
SCHLUESSEL = {"analyse": "auffaelligkeiten", "ursachen": "ursachen",
              "empfehlung": "empfehlungen", "kontrolle": "urteil"}
SYSTEM = {"analyse": prompts.ANALYSE, "ursachen": prompts.URSACHEN,
          "empfehlung": prompts.EMPFEHLUNG, "kontrolle": prompts.KONTROLLE}


def _id(wert):
    """'F08 [Engpass: …]' → 'F08' – kleine Modelle schreiben oft mehr als die ID."""
    treffer = re.search(r"[FAUE]\d+", str(wert))
    return treffer.group(0) if treffer else wert


def ids_bereinigen(obj):
    if isinstance(obj, dict):
        return {k: ([_id(x) for x in v] if k in ("fakten", "zu_ursachen") and isinstance(v, list)
                    else _id(v) if k in ("hebel_fakt", "zu", "id") else ids_bereinigen(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [ids_bereinigen(x) for x in obj]
    return obj


@dataclass
class Ergebnis:
    faktenblatt: Faktenblatt
    analyse: dict
    ursachen: dict
    empfehlung: dict
    kontrolle: dict
    befunde: list
    ersparnis: list
    runden: int
    modell: str
    verbrauch: dict
    protokoll: list = field(default_factory=list)


class BeraterTeam:
    def __init__(self, modell: Modell, max_runden: int = 2,
                 fortschritt: Callable[[str], None] | None = None):
        self.modell = modell
        self.max_runden = max_runden
        self.fortschritt = fortschritt or (lambda text: None)
        self.protokoll: list[dict] = []

    # ------------------------------------------------------------------ ein Agent
    def _agent(self, rolle: str, nachricht: str, runde: int) -> dict:
        self.fortschritt(f"{rolle.capitalize()}-Agent arbeitet (Runde {runde}) …")
        start = time.time()
        text = self.modell.chat(SYSTEM[rolle], nachricht)
        for versuch in range(2):
            try:
                daten = ids_bereinigen(lies_json(text))
                if SCHLUESSEL[rolle] not in daten:
                    raise ValueError(f"Schlüssel „{SCHLUESSEL[rolle]}“ fehlt")
                break
            except (ValueError, json.JSONDecodeError) as e:
                if versuch == 1:
                    raise RuntimeError(f"{rolle}-Agent liefert kein gültiges JSON: {e}\n{text[:500]}") from e
                text = self.modell.chat(SYSTEM[rolle], nachricht + "\n\n" + prompts.JSON_NOCHMAL.format(fehler=e))
        self.protokoll.append({"agent": rolle, "runde": runde, "sekunden": round(time.time() - start, 1),
                               "eingabe": nachricht, "ausgabe": daten})
        return daten

    @staticmethod
    def _j(obj) -> str:
        return json.dumps(obj, ensure_ascii=False, indent=1)

    def _nachricht(self, rolle, fb, erg, kritik=None, vorher=None) -> str:
        teile = [fb.text()]
        if rolle in ("ursachen", "empfehlung", "kontrolle"):
            teile.append("AUFFÄLLIGKEITEN (Analyse-Agent):\n" + self._j(erg["analyse"]))
        if rolle in ("empfehlung", "kontrolle"):
            teile.append("URSACHEN (Ursachen-Agent):\n" + self._j(erg["ursachen"]))
        if rolle == "kontrolle":
            teile.append("EMPFEHLUNGEN (Empfehlungs-Agent):\n" + self._j(erg["empfehlung"]))
            teile.append("BERECHNETE ERSPARNIS (Programm):\n" + self._j(erg["ersparnis"]))
            teile.append("AUTOMATISCHE PRÜFUNG (Programm):\n" + (self._j(erg["befunde"]) if erg["befunde"] else "keine Befunde"))
        text = "\n\n".join(teile)
        if kritik:
            text += "\n\n" + prompts.UEBERARBEITEN.format(kritik=self._j(kritik), vorher=self._j(vorher))
        return text

    # ------------------------------------------------------------------ Ablauf
    def starte(self, fb: Faktenblatt) -> Ergebnis:
        erg: dict = {}
        kritik: list = []
        runde = 1
        ab = 0                                    # ab welcher Stufe (neu) gearbeitet wird
        while True:
            for stufe in STUFEN[ab:]:
                eigene = [k for k in kritik if k.get("an") == stufe]
                erg[stufe] = self._agent(stufe, self._nachricht(stufe, fb, erg, eigene or None,
                                                                erg.get(stufe) if eigene else None), runde)
            self.fortschritt("Automatische Prüfung (Code) …")
            erg["befunde"] = pruefe(fb, erg["analyse"], erg["ursachen"], erg["empfehlung"])
            erg["ersparnis"] = ersparnis(fb, erg["empfehlung"])
            erg["kontrolle"] = self._agent("kontrolle", self._nachricht("kontrolle", fb, erg), runde)

            fehler = [b for b in erg["befunde"] if b["schwere"] == "fehler"]
            kritik = list(erg["kontrolle"].get("kritik", []))
            kritik += [{"an": b["an"], "punkt": b["text"], "vorschlag": "Korrigieren (automatische Prüfung)"}
                       for b in fehler]
            nochmal = erg["kontrolle"].get("urteil") == "ueberarbeiten" or fehler
            if not nochmal or runde > self.max_runden:
                break
            betroffen = [s for s in STUFEN if any(k.get("an") == s for k in kritik)]
            if not betroffen:
                break
            ab = STUFEN.index(betroffen[0])
            runde += 1
            self.fortschritt(f"Kontrolle verlangt Überarbeitung → Runde {runde} ab {betroffen[0].capitalize()}-Agent")

        self.fortschritt("Fertig.")
        return Ergebnis(fb, erg["analyse"], erg["ursachen"], erg["empfehlung"], erg["kontrolle"],
                        erg["befunde"], erg["ersparnis"], runde, repr(self.modell),
                        dict(self.modell.verbrauch), self.protokoll)
