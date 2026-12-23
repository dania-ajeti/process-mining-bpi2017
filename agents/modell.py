"""Anbindung an ein Sprachmodell – austauschbar mit einer Einstellung.

| Anbieter   | Kosten              | Daten verlassen den Rechner? | Einstellung                         |
|------------|---------------------|------------------------------|-------------------------------------|
| ollama     | 0 € (lokal)         | nein                         | Ollama-App + Modell installieren    |
| anthropic  | wenige Cent/Bericht | ja                           | ANTHROPIC_API_KEY                   |
| openai     | je nach Anbieter    | ja                           | PM_KI_URL + PM_KI_KEY (z. B. Gemini) |
| attrappe   | 0 €                 | nein                         | nichts – feste Testantworten        |

Nur Standardbibliothek (urllib) – keine zusätzlichen Pakete nötig.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

STANDARD_MODELL = {
    "ollama": "qwen2.5:7b",
    "anthropic": "claude-sonnet-5-5",
    "openai": None,   # Modellname des Anbieters über PM_KI_MODELL oder --modell angeben
    "attrappe": "attrappe",
}


class ModellFehler(RuntimeError):
    pass


def _post(url: str, daten: dict, kopf: dict, timeout: int) -> dict:
    anfrage = urllib.request.Request(url, data=json.dumps(daten).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **kopf})
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            return json.loads(antwort.read().decode())
    except urllib.error.HTTPError as e:
        raise ModellFehler(f"{url} antwortet mit Fehler {e.code}: {e.read().decode()[:300]}") from e
    except urllib.error.URLError as e:
        raise ModellFehler(f"{url} nicht erreichbar ({e.reason}). Läuft der Dienst?") from e


class Modell:
    """Einheitliche Schnittstelle: chat(system, nachricht) → Text."""

    def __init__(self, anbieter: str | None = None, modell: str | None = None,
                 temperatur: float = 0.2, timeout: int = 600):
        self.anbieter = (anbieter or os.getenv("PM_KI_ANBIETER", "ollama")).lower()
        if self.anbieter not in STANDARD_MODELL:
            raise ValueError(f"Unbekannter Anbieter: {self.anbieter} (möglich: {', '.join(STANDARD_MODELL)})")
        self.modell = modell or os.getenv("PM_KI_MODELL") or STANDARD_MODELL[self.anbieter]
        if not self.modell:
            raise ValueError("Für diesen Anbieter bitte einen Modellnamen angeben (--modell oder PM_KI_MODELL).")
        self.temperatur = temperatur
        self.timeout = timeout
        self.verbrauch = {"aufrufe": 0, "eingabe_tokens": 0, "ausgabe_tokens": 0, "sekunden": 0.0}

    def __repr__(self):
        return f"{self.anbieter}/{self.modell}"

    def chat(self, system: str, nachricht: str, json_modus: bool = True) -> str:
        start = time.time()
        if self.anbieter == "ollama":
            text, ein, aus = self._ollama(system, nachricht, json_modus)
        elif self.anbieter == "anthropic":
            text, ein, aus = self._anthropic(system, nachricht)
        elif self.anbieter == "openai":
            text, ein, aus = self._openai(system, nachricht, json_modus)
        else:
            from .attrappe import antwort
            text, ein, aus = antwort(system, nachricht), 0, 0
        self.verbrauch["aufrufe"] += 1
        self.verbrauch["eingabe_tokens"] += ein
        self.verbrauch["ausgabe_tokens"] += aus
        self.verbrauch["sekunden"] += time.time() - start
        return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()

    # ------------------------------------------------------------------ Anbieter
    def _ollama(self, system, nachricht, json_modus):
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if not host.startswith("http"):
            host = "http://" + host
        daten = {"model": self.modell, "stream": False, "think": False,
                 "options": {"temperature": self.temperatur, "num_ctx": 16384},
                 "messages": [{"role": "system", "content": system}, {"role": "user", "content": nachricht}]}
        if json_modus:
            daten["format"] = "json"
        try:
            r = _post(f"{host}/api/chat", daten, {}, self.timeout)
        except ModellFehler as e:
            if "think" in str(e):   # ältere Ollama-Versionen kennen "think" nicht
                daten.pop("think")
                r = _post(f"{host}/api/chat", daten, {}, self.timeout)
            elif "not found" in str(e):
                raise ModellFehler(f"Modell „{self.modell}“ fehlt. Im Terminal: ollama pull {self.modell}") from e
            else:
                raise
        return r["message"]["content"], r.get("prompt_eval_count", 0), r.get("eval_count", 0)

    def _anthropic(self, system, nachricht):
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise ModellFehler("ANTHROPIC_API_KEY fehlt (Umgebungsvariable setzen, nie in den Code schreiben).")
        daten = {"model": self.modell, "max_tokens": 4000, "temperature": self.temperatur,
                 "system": system, "messages": [{"role": "user", "content": nachricht}]}
        r = _post("https://api.anthropic.com/v1/messages", daten,
                  {"x-api-key": key, "anthropic-version": "2023-06-01"}, self.timeout)
        text = "".join(b.get("text", "") for b in r["content"])
        u = r.get("usage", {})
        return text, u.get("input_tokens", 0), u.get("output_tokens", 0)

    def _openai(self, system, nachricht, json_modus):
        url = os.getenv("PM_KI_URL", "https://generativelanguage.googleapis.com/v1beta/openai/").rstrip("/")
        key = os.getenv("PM_KI_KEY")
        if not key:
            raise ModellFehler("PM_KI_KEY fehlt (API-Schlüssel des Anbieters als Umgebungsvariable setzen).")
        daten = {"model": self.modell, "temperature": self.temperatur,
                 "messages": [{"role": "system", "content": system}, {"role": "user", "content": nachricht}]}
        if json_modus:
            daten["response_format"] = {"type": "json_object"}
        r = _post(f"{url}/chat/completions", daten, {"Authorization": f"Bearer {key}"}, self.timeout)
        u = r.get("usage", {})
        return r["choices"][0]["message"]["content"], u.get("prompt_tokens", 0), u.get("completion_tokens", 0)


def lies_json(text: str) -> dict:
    """Holt das JSON-Objekt aus einer Modellantwort (auch wenn drumherum Text oder ```json steht)."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start, ende = text.find("{"), text.rfind("}")
    if start == -1 or ende <= start:
        raise ValueError("Keine JSON-Antwort gefunden")
    return json.loads(text[start:ende + 1])
