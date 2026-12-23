"""Prozess-Copilot – alles in einer Oberfläche: Projekte, Analyse, Monitor, Prognose, KI-Berater, Berichte.

Starten (im Projektordner):  .venv/bin/streamlit run copilot_app.py
Mit Passwortschutz:          COPILOT_PASSWORT="geheim" .venv/bin/streamlit run copilot_app.py
"""
import hmac
import os

import streamlit as st

from copilot import projekte
from copilot.oberflaeche import (seite_uebersicht, seite_einrichten, seite_analyse, seite_monitor,
                                 seite_prognose, seite_berater, seite_berichte, seite_hilfe)

st.set_page_config(page_title="Prozess-Copilot", page_icon="🧭", layout="wide")

# ====================================================================== Login (optional)
passwort = os.getenv("COPILOT_PASSWORT")
if passwort and not st.session_state.get("angemeldet"):
    st.title("🧭 Prozess-Copilot")
    with st.form("login"):
        eingabe = st.text_input("Passwort", type="password")
        if st.form_submit_button("Anmelden"):
            if hmac.compare_digest(eingabe, passwort):
                st.session_state["angemeldet"] = True
                st.rerun()
            st.error("Falsches Passwort.")
    st.stop()


# ====================================================================== Navigation
with st.sidebar:
    st.markdown("### 🧭 Prozess-Copilot")
    namen = projekte.alle()
    if namen:
        aktuell = st.session_state.get("projekt")
        st.session_state["projekt"] = st.selectbox("Projekt", namen, namen.index(aktuell) if aktuell in namen else 0)

seiten = st.navigation({
    "Start": [st.Page(seite_uebersicht, title="Übersicht", icon="🏠", default=True),
              st.Page(seite_einrichten, title="Projekt einrichten", icon="⚙️")],
    "Auswerten": [st.Page(seite_analyse, title="Analyse", icon="📊"),
                  st.Page(seite_monitor, title="Monitor", icon="🚨"),
                  st.Page(seite_prognose, title="Prognose", icon="🔮")],
    "KI & Berichte": [st.Page(seite_berater, title="KI-Beraterteam", icon="🤖"),
                      st.Page(seite_berichte, title="Berichte", icon="📨"),
                      st.Page(seite_hilfe, title="Hilfe", icon="❓")],
})
seiten.run()
