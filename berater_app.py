"""KI-Beraterteam – Web-Oberfläche.

Starten (im Projektordner):  .venv/bin/streamlit run berater_app.py
"""
import io
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from pmtool import Spalten, lade_datei, vorschlag_spalten
from agents.bericht import bericht_markdown
from agents.fakten import erstelle_faktenblatt
from agents.modell import Modell, ModellFehler, STANDARD_MODELL
from agents.team import BeraterTeam
from agents.__main__ import BPI, BPI_ERGEBNIS, BEISPIEL, BEISPIEL_CACHE, lade_beispiel

st.set_page_config(page_title="KI-Beraterteam", page_icon="🤖", layout="wide")


@st.cache_data(show_spinner="Datei wird gelesen …")
def lade(inhalt: bytes | None, name: str):
    if inhalt is None:
        return lade_beispiel()
    return lade_datei(io.BytesIO(inhalt), name)


@st.cache_data(show_spinner="Faktenblatt wird berechnet …")
def faktenblatt(df, sp_dict, titel, lc, ergebnis, minuten, satz):
    return erstelle_faktenblatt(df, Spalten(**sp_dict), titel, list(lc) if lc else None,
                                list(ergebnis) if ergebnis else None, minuten, satz)


# ------------------------------------------------------------------ Seitenleiste: Daten
st.sidebar.title("🤖 KI-Beraterteam")
st.sidebar.caption("Vier KI-Agenten werten einen Event Log aus – wie ein Beraterteam.")
datei = st.sidebar.file_uploader("1. Event Log", type=["csv", "xlsx", "xls", "parquet", "xes", "gz"])
if datei is not None:
    df, beispiel = lade(datei.getvalue(), datei.name), False
elif BEISPIEL.exists() or BEISPIEL_CACHE.exists():
    df, beispiel = lade(None, "beispiel"), True
    st.sidebar.info("Beispiel: Kreditanträge (BPI 2017)")
else:
    st.title("KI-Beraterteam")
    st.info("Lade links einen Event Log hoch (Fall, Schritt, Zeit).")
    st.stop()

alle = list(df.columns)
keine = "— keine —"
vorschlag = BPI if beispiel else vorschlag_spalten(df)


def auswahl(label, schluessel, pflicht=True):
    optionen = alle if pflicht else [keine] + alle
    v = vorschlag.get(schluessel)
    wert = st.sidebar.selectbox(label, optionen, index=optionen.index(v) if v in optionen else 0)
    return None if wert == keine else wert


with st.sidebar.expander("2. Spalten", expanded=not beispiel):
    sp_dict = {"fall": auswahl("Fall", "fall"), "schritt": auswahl("Schritt", "schritt"),
               "zeit": auswahl("Zeit", "zeit"), "ressource": auswahl("Mitarbeiter", "ressource", False),
               "lifecycle": auswahl("Lifecycle", "lifecycle", False)}
lc = None
if sp_dict["lifecycle"]:
    werte = sorted(df[sp_dict["lifecycle"]].dropna().astype(str).unique())
    lc = st.sidebar.multiselect("Lifecycle-Werte", werte, default=["complete"] if "complete" in werte else werte)
schritte = sorted(df[sp_dict["schritt"]].dropna().astype(str).unique())
ergebnis = st.sidebar.multiselect(
    "Ergebnis-Schritte (Reihenfolge = Vorrang)", schritte,
    default=[s for s in BPI_ERGEBNIS if s in schritte] if beispiel else [],
    help="Schritte, die das Ergebnis eines Falls festlegen, z. B. „Bezahlt“, „Abgelehnt“, „Storniert“.")

# ------------------------------------------------------------------ Seitenleiste: KI
st.sidebar.subheader("3. KI-Modell")
anbieter = st.sidebar.selectbox(
    "Anbieter", ["ollama", "anthropic", "openai", "attrappe"],
    format_func={"ollama": "Ollama (lokal, kostenlos)", "anthropic": "Claude (Cloud, volle Leistung)",
                 "openai": "OpenAI-kompatibel (z. B. Gemini)", "attrappe": "Attrappe (Test ohne KI)"}.get)
modellname = st.sidebar.text_input("Modell", STANDARD_MODELL[anbieter] or "")
if anbieter in ("anthropic", "openai"):
    env = "ANTHROPIC_API_KEY" if anbieter == "anthropic" else "PM_KI_KEY"
    if not os.getenv(env):
        key = st.sidebar.text_input(f"API-Schlüssel ({env})", type="password",
                                    help="Wird nur in dieser Sitzung genutzt, nicht gespeichert.")
        if key:
            os.environ[env] = key
    if anbieter == "openai":
        os.environ["PM_KI_URL"] = st.sidebar.text_input(
            "Adresse", os.getenv("PM_KI_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"))
    st.sidebar.warning("Cloud: das Faktenblatt (nur Kennzahlen, keine Rohdaten) wird an den Anbieter gesendet.")
runden = st.sidebar.slider("Max. Überarbeitungsrunden", 0, 3, 2)

st.sidebar.subheader("4. Kostenannahmen")
satz = st.sidebar.number_input("Stundensatz (€)", 10.0, 300.0, 45.0, 5.0)
minuten = st.sidebar.number_input("Minuten pro Wiederholung", 1.0, 240.0, 10.0, 1.0)

# ------------------------------------------------------------------ Hauptbereich
titel = "Kreditanträge einer Bank (BPI Challenge 2017)" if beispiel else Path(datei.name).stem
st.title("🤖 KI-Beraterteam")
st.markdown("**Ablauf:** Python berechnet das Faktenblatt → **Analyse-Agent** → **Ursachen-Agent** → "
            "**Empfehlungs-Agent** → Prüfung durch Code → **Kontroll-Agent** (verlangt bei Fehlern eine Überarbeitung).")

fb = faktenblatt(df, sp_dict, titel, tuple(lc) if lc else None, tuple(ergebnis), minuten, satz)
with st.expander(f"📋 Faktenblatt ({len(fb.fakten)} Fakten) – nur damit dürfen die Agenten arbeiten"):
    st.dataframe(pd.DataFrame([{"ID": f.id, "Art": f.kategorie, "Fakt": f.text} for f in fb.fakten]),
                 hide_index=True, width="stretch")

if st.button("▶️ Beraterteam starten", type="primary"):
    try:
        modell = Modell(anbieter, modellname or None)
    except ValueError as e:
        st.error(str(e))
        st.stop()
    with st.status(f"Beraterteam arbeitet mit {modell} …", expanded=True) as status:
        team = BeraterTeam(modell, runden, fortschritt=st.write)
        try:
            st.session_state["ergebnis"] = team.starte(fb)
            status.update(label="Fertig ✅", state="complete", expanded=False)
        except (ModellFehler, RuntimeError) as e:
            status.update(label="Fehler", state="error")
            st.error(str(e))
            if anbieter == "ollama":
                st.info("Läuft Ollama? Im Terminal: `ollama serve` bzw. die Ollama-App öffnen, "
                        f"und einmalig `ollama pull {modell.modell}`.")
            st.stop()

e = st.session_state.get("ergebnis")
if e:
    sp = {s["id"]: s for s in e.ersparnis}
    c = st.columns(4)
    c[0].metric("Qualitätskontrolle", e.kontrolle.get("urteil", "–"))
    c[1].metric("Runden", e.runden)
    c[2].metric("Befunde der Prüfung", len(e.befunde))
    c[3].metric("Ersparnis Arbeitszeit", f"{sum(s.get('eur_pro_jahr', 0) for s in e.ersparnis):,.0f} €/Jahr".replace(",", "."))

    t = st.tabs(["📄 Bericht", "🔎 Ablauf der Agenten", "⬇️ Download"])
    md = bericht_markdown(e)
    with t[0]:
        st.markdown(md)
    with t[1]:
        st.caption("Jeder Schritt ist nachvollziehbar: was ein Agent bekommen und was er geantwortet hat.")
        for p in e.protokoll:
            with st.expander(f"Runde {p['runde']} · {p['agent'].capitalize()}-Agent · {p['sekunden']} s"):
                st.json(p["ausgabe"])
    with t[2]:
        st.download_button("Bericht (Markdown)", md, "ki_bericht.md", "text/markdown")
        st.download_button("Protokoll (JSON)", json.dumps(
            {"faktenblatt": e.faktenblatt.als_dict(), "protokoll": e.protokoll, "befunde": e.befunde,
             "ersparnis": e.ersparnis}, ensure_ascii=False, indent=1, default=str),
            "ki_protokoll.json", "application/json")
