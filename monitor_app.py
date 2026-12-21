"""Process-Monitor – verbindet sich mit einer Unternehmensdatenbank und überwacht Prozesse live.

Starten (im Projektordner):  .venv/bin/streamlit run monitor_app.py
"""
from datetime import datetime, timezone
from pathlib import Path
import os

import altair as alt
import pandas as pd
import streamlit as st

from pmtool import (
    Spalten, vorschlag_spalten, vorbereiten, steckbrief, fall_tabelle, kanten, engpaesse,
    varianten, end_schritte_vorschlag, fall_status, wartezeit_profil, warnungen, verlauf,
    teste_verbindung, lade_aus_datenbank, tabellen,
)

BLAU = "#257de0"
SIM_DB = Path(__file__).parent / "data" / "bank_simulation.db"
STANDARD_URL = os.environ.get("PM_DB_URL", f"sqlite:///{SIM_DB}")
STANDARD_SQL = ("SELECT fall_id, aktivitaet, zeitstempel, mitarbeiter, kreditbetrag\n"
                "FROM ereignisse\n"
                "WHERE herkunft IN ('Application', 'Offer')")

st.set_page_config(page_title="Process-Monitor", page_icon="📡", layout="wide")


def zahl(x, nachkomma=0):
    return f"{x:,.{nachkomma}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def dauer(stunden):
    if pd.isna(stunden):
        return "–"
    if stunden < 1:
        return f"{zahl(stunden * 60)} min"
    if stunden < 48:
        return f"{zahl(stunden, 1)} h"
    return f"{zahl(stunden / 24, 1)} Tage"


# ------------------------------------------------------------------ Seitenleiste: Verbindung
st.sidebar.title("📡 Process-Monitor")
st.sidebar.caption("Überwacht Prozesse direkt aus der Datenbank des Unternehmens.")

st.sidebar.subheader("1. Datenbank")
url = st.sidebar.text_input(
    "Verbindung (SQLAlchemy-URL)", STANDARD_URL, type="password",
    help="Beispiele:\n- sqlite:///pfad/zur/datei.db\n- postgresql+psycopg2://nutzer:passwort@server:5432/db\n"
         "- mysql+pymysql://nutzer:passwort@server:3306/db\n\n"
         "Tipp: einen Nutzer mit reinen Leserechten verwenden. Die URL kann auch über die "
         "Umgebungsvariable PM_DB_URL gesetzt werden.")
sql = st.sidebar.text_area("Abfrage (nur SELECT)", STANDARD_SQL, height=110)

if url.startswith("sqlite:///") and not Path(url.removeprefix("sqlite:///")).exists():
    st.title("Process-Monitor")
    st.warning("Die Datenbank wurde nicht gefunden.")
    st.markdown("Zum Ausprobieren gibt es eine **simulierte Bank-Datenbank**. Im Terminal, im Projektordner:\n"
                "```\n.venv/bin/python -m simulation.bank_datenbank erstellen\n```\n"
                "Danach diese Seite neu laden.")
    st.stop()

ok, meldung = teste_verbindung(url)
if not ok:
    st.title("Process-Monitor")
    st.error(meldung)
    st.stop()
with st.sidebar.expander("Tabellen in der Datenbank"):
    st.write(", ".join(t for t in tabellen(url) if not t.startswith("_")))

st.sidebar.subheader("2. Aktualisierung")
auto = st.sidebar.toggle("Automatisch aktualisieren", value=True)
intervall = st.sidebar.select_slider("Alle … Sekunden", [10, 30, 60, 300, 900], value=30, disabled=not auto)


@st.cache_data(ttl=5, show_spinner=False)
def hole_daten(url, sql):
    return lade_aus_datenbank(url, sql)


def sim_uhr(url):
    try:
        u = lade_aus_datenbank(url, "SELECT jetzt FROM sim_uhr")
        return pd.Timestamp(u.iloc[0, 0], tz="UTC")
    except Exception:  # noqa: BLE001 – keine Simulation vorhanden
        return None


# Daten einmal laden, um Spalten zuordnen zu können
try:
    roh = hole_daten(url, sql)
except Exception as fehler:  # noqa: BLE001
    st.error(f"Abfrage fehlgeschlagen: {fehler}")
    st.stop()

st.sidebar.subheader("3. Spalten zuordnen")
vor = vorschlag_spalten(roh)
alle = list(roh.columns)
keine = "— keine —"


def auswahl(label, schluessel, pflicht=True):
    optionen = alle if pflicht else [keine] + alle
    v = vor.get(schluessel)
    wert = st.sidebar.selectbox(label, optionen, index=optionen.index(v) if v in optionen else 0)
    return None if wert == keine else wert


sp_dict = {"fall": auswahl("Fall", "fall"), "schritt": auswahl("Schritt", "schritt"),
           "zeit": auswahl("Zeit", "zeit"), "ressource": auswahl("Mitarbeiter (optional)", "ressource", False),
           "lifecycle": None}
if len({sp_dict["fall"], sp_dict["schritt"], sp_dict["zeit"]}) < 3:
    st.error("Fall, Schritt und Zeit müssen drei verschiedene Spalten sein.")
    st.stop()

log_basis, _ = vorbereiten(roh, Spalten(**sp_dict))
schritte = sorted(log_basis["schritt"].unique())

st.sidebar.subheader("4. Regeln")
uhr_optionen = ["Aktuelle Uhrzeit", "Neuester Zeitstempel in den Daten"]
if sim_uhr(url) is not None:
    uhr_optionen.insert(0, "Simulationsuhr")
uhr = st.sidebar.radio("„Jetzt“ ist …", uhr_optionen,
                       help="Für echte Systeme: aktuelle Uhrzeit. Für die Simulation: Simulationsuhr.")
end_schritte = st.sidebar.multiselect(
    "Mit diesen Schritten ist ein Fall abgeschlossen", schritte,
    default=[s for s in end_schritte_vorschlag(log_basis) if s in schritte])
grenze_modus = st.sidebar.radio("Warnen, wenn ein Fall länger wartet als …",
                                ["üblich (aus Erfahrung)", "feste Grenze"])
if grenze_modus.startswith("üblich"):
    quantil = st.sidebar.slider("„Üblich“ = so viel % der bisherigen Fälle waren schneller", 50, 99, 90) / 100
    faktor = st.sidebar.slider("Toleranz-Faktor", 1.0, 3.0, 1.0, 0.1)
    feste = None
else:
    quantil, faktor = 0.9, 1.0
    feste = st.sidebar.number_input("Grenze in Stunden", 1.0, 2000.0, 72.0, 1.0)
min_grenze = st.sidebar.number_input("Mindest-Grenze (Stunden)", 0.0, 500.0, 24.0, 1.0,
                                     help="Verhindert Warnungen bei Schritten, die normalerweise sofort folgen.")


# ------------------------------------------------------------------ Hauptbereich (aktualisiert sich selbst)
@st.fragment(run_every=intervall if auto else None)
def dashboard():
    daten = hole_daten(url, sql)
    log, _ = vorbereiten(daten, Spalten(**sp_dict))
    if uhr == "Simulationsuhr":
        jetzt = sim_uhr(url)
    elif uhr == "Aktuelle Uhrzeit":
        jetzt = pd.Timestamp(datetime.now(timezone.utc))
    else:
        jetzt = log["zeit"].max()

    status = fall_status(log, end_schritte, jetzt)
    profil = wartezeit_profil(log, quantil)
    warn = warnungen(status, profil, faktor, feste, min_grenze)
    offen = status[status["offen"]]

    kopf_l, kopf_r = st.columns([3, 1])
    kopf_l.title("Process-Monitor")
    kopf_r.markdown(f"<div style='text-align:right;padding-top:1.6rem;color:#666'>Stand: <b>{jetzt:%d.%m.%Y %H:%M}</b>"
                    f"<br>aktualisiert {datetime.now():%H:%M:%S}</div>", unsafe_allow_html=True)

    c = st.columns(5)
    c[0].metric("Offene Fälle", zahl(len(offen)))
    c[1].metric("⚠️ Warnungen", zahl(len(warn)))
    c[2].metric("🔴 Kritisch", zahl((warn["stufe"] == "Kritisch").sum()) if len(warn) else "0")
    c[3].metric("Ø Alter offener Fälle", f"{zahl(offen['alter_tage'].mean(), 1)} Tage" if len(offen) else "–")
    neu_7 = (status["start"] > jetzt - pd.Timedelta(days=7)).sum()
    c[4].metric("Neue Fälle (7 Tage)", zahl(neu_7))

    tabs = st.tabs(["⚠️ Warnungen", "📋 Offene Fälle", "📈 Verlauf", "📚 Historische Analyse"])

    with tabs[0]:
        if warn.empty:
            st.success("Keine Fälle über der Grenze. 👍")
        else:
            st.caption("Fälle, die nach ihrem letzten Schritt länger warten als üblich. "
                       "Überschreitung 2 = doppelt so lange wie die Grenze.")
            zeige = pd.DataFrame({
                "Stufe": warn["stufe"].map({"Kritisch": "🔴 Kritisch", "Achtung": "🟠 Achtung"}),
                "Fall": warn["fall"],
                "Letzter Schritt": warn["letzter_schritt"],
                "Wartet seit": warn["wartet_seit_h"].map(dauer),
                "Grenze": warn["grenze_h"].map(dauer),
                "Überschreitung": warn["ueberschreitung"].round(1),
                "Fall-Alter": warn["alter_tage"].map(lambda t: f"{zahl(t, 1)} Tage"),
            })
            if "letzte_ressource" in warn:
                zeige["Zuletzt bearbeitet von"] = warn["letzte_ressource"]
            st.dataframe(zeige, hide_index=True, width="stretch", height=420)
            st.download_button("Warnliste als CSV herunterladen", zeige.to_csv(index=False).encode("utf-8"),
                               "warnungen.csv", "text/csv")
            st.markdown("**Wo hängen die gewarnten Fälle?**")
            nach = warn["letzter_schritt"].value_counts().rename_axis("schritt").reset_index(name="faelle")
            st.altair_chart(alt.Chart(nach).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
                x=alt.X("faelle:Q", title="Fälle mit Warnung"),
                y=alt.Y("schritt:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
                tooltip=["schritt", "faelle"]), width="stretch")

    with tabs[1]:
        st.caption("Alle Fälle, die noch nicht abgeschlossen sind, mit ihrem aktuellen Schritt.")
        je_schritt = (offen.groupby("letzter_schritt")
                      .agg(faelle=("fall", "size"), wartet_median_h=("wartet_seit_h", "median"))
                      .sort_values("faelle", ascending=False).reset_index())
        st.altair_chart(alt.Chart(je_schritt).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
            x=alt.X("faelle:Q", title="Offene Fälle"),
            y=alt.Y("letzter_schritt:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
            tooltip=[alt.Tooltip("letzter_schritt", title="Schritt"), alt.Tooltip("faelle:Q", title="Fälle"),
                     alt.Tooltip("wartet_median_h:Q", title="Wartet (Median, h)", format=",.1f")]),
            width="stretch")
        liste = offen.sort_values("wartet_seit_h", ascending=False)
        st.dataframe(pd.DataFrame({
            "Fall": liste["fall"], "Aktueller Schritt": liste["letzter_schritt"],
            "Wartet seit": liste["wartet_seit_h"].map(dauer),
            "Fall-Alter": liste["alter_tage"].map(lambda t: f"{zahl(t, 1)} Tage"),
            "Schritte bisher": liste["anzahl_events"]}), hide_index=True, width="stretch", height=360)

    with tabs[2]:
        v = verlauf(log, end_schritte, "W")
        v = v[v["zeitraum"] >= v["zeitraum"].max() - pd.Timedelta(weeks=26)]
        lang = v.melt("zeitraum", var_name="art", value_name="faelle")
        lang["art"] = lang["art"].map({"neu": "Neue Fälle", "abgeschlossen": "Abgeschlossene Fälle"})
        st.markdown("**Neue und abgeschlossene Fälle pro Woche (letzte 26 Wochen)**")
        st.altair_chart(alt.Chart(lang).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=60)).encode(
            x=alt.X("zeitraum:T", title=None),
            y=alt.Y("faelle:Q", title="Fälle"),
            color=alt.Color("art:N", title=None, scale=alt.Scale(range=[BLAU, "#191919"]),
                            legend=alt.Legend(orient="top")),
            tooltip=[alt.Tooltip("zeitraum:T", title="Woche ab", format="%d.%m.%Y"), "art",
                     alt.Tooltip("faelle:Q", title="Fälle")]), width="stretch")
        st.caption("Liegen „Neue“ dauerhaft über „Abgeschlossene“, staut sich Arbeit an.")

    with tabs[3]:
        st.caption("Die Analysen aus dem Analyse-Tool – auf alle bisherigen Daten der Datenbank.")
        sb = steckbrief(log)
        faelle = fall_tabelle(log)
        h = st.columns(4)
        h[0].metric("Fälle gesamt", zahl(sb["faelle"]))
        h[1].metric("Events gesamt", zahl(sb["events"]))
        fertig = faelle[faelle["letzter_schritt"].isin(end_schritte)]
        h[2].metric("Durchlaufzeit abgeschl. Fälle (Median)",
                    f"{zahl(fertig['dauer_tage'].median(), 1)} Tage" if len(fertig) else "–")
        h[3].metric("Daten seit", f"{sb['von']:%d.%m.%Y}")
        st.markdown("**Größte Engpässe**")
        e = engpaesse(kanten(log), 8)
        st.dataframe(pd.DataFrame({
            "Übergang": e["von"] + " → " + e["nach"], "Anzahl": e["anzahl"],
            "Wartezeit (Median)": e["warte_median_h"].map(dauer),
            "Gesamt (Tage)": e["warte_summe_tage"].map(zahl)}), hide_index=True, width="stretch")
        st.markdown("**Häufigste Abläufe**")
        v = varianten(faelle, 5)
        st.dataframe(pd.DataFrame({"Fälle": v["faelle"], "Anteil %": v["anteil_prozent"],
                                   "Dauer (Median)": v["dauer_median_tage"].map(lambda t: f"{zahl(t, 1)} Tage"),
                                   "Ablauf": v["variante"]}), hide_index=True, width="stretch")
        st.markdown("**Erfahrungswerte, aus denen die Warngrenzen berechnet werden**")
        st.dataframe(pd.DataFrame({
            "Nach Schritt": profil["schritt"], "Anzahl": profil["anzahl"],
            "Wartezeit Median": profil["median_h"].map(dauer),
            f"Grenze ({int(quantil * 100)} %)": profil["grenze_h"].map(dauer)}),
            hide_index=True, width="stretch")


dashboard()
