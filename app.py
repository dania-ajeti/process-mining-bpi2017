"""Process-Mining-Tool – Web-Oberfläche.

Starten (im Projektordner):  .venv/bin/streamlit run app.py
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from pmtool import (
    Spalten, lade_datei, vorschlag_spalten, vorbereiten, steckbrief, fehlende_werte,
    fall_tabelle, varianten, kanten, engpaesse, schleifen, kosten_schleifen,
    prozesslandkarte_dot, schritt_je_ressource,
)
from pmtool.erkenntnisse import gleichzeitige_schritte

BLAU = "#257de0"
BEISPIEL = Path(__file__).parent / "data" / "raw" / "BPI Challenge 2017.xes.gz"

st.set_page_config(page_title="Process-Mining-Tool", page_icon="🔍", layout="wide")


def zahl(x, nachkomma=0):
    """Deutsche Zahlenschreibweise: 1.234,5"""
    text = f"{x:,.{nachkomma}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def dauer(stunden):
    if pd.isna(stunden):
        return "–"
    if stunden < 1:
        return f"{zahl(stunden * 60)} min"
    if stunden < 48:
        return f"{zahl(stunden, 1)} h"
    return f"{zahl(stunden / 24, 1)} Tage"


@st.cache_data(show_spinner="Datei wird gelesen …")
def lade(inhalt: bytes | None, name: str, pfad: str | None):
    if pfad:
        return lade_datei(pfad, name)
    import io
    return lade_datei(io.BytesIO(inhalt), name)


@st.cache_data(show_spinner="Analyse läuft …")
def analysiere(df, sp_dict, lifecycle_werte):
    sp = Spalten(**sp_dict)
    log, info = vorbereiten(df, sp, lifecycle_werte)
    faelle = fall_tabelle(log)
    k = kanten(log)
    return log, info, faelle, k


# ------------------------------------------------------------------ Seitenleiste: Daten
st.sidebar.title("🔍 Process-Mining-Tool")
st.sidebar.caption("Analysiert jeden Event Log: CSV, Excel, Parquet oder XES.")

datei = st.sidebar.file_uploader("1. Event Log hochladen",
                                 type=["csv", "xlsx", "xls", "parquet", "xes", "gz"])
if datei is not None:
    df = lade(datei.getvalue(), datei.name, None)
elif BEISPIEL.exists() and st.sidebar.toggle("Beispiel: Kreditanträge (BPI 2017)", value=True,
                                             help="Wird ausgeblendet, sobald du eine eigene Datei hochlädst."):
    df = lade(None, BEISPIEL.name, str(BEISPIEL))
else:
    st.title("Process-Mining-Tool")
    st.markdown(
        "Lade links einen **Event Log** hoch. Er braucht mindestens drei Spalten:\n\n"
        "| Spalte | Bedeutung | Beispiel |\n|---|---|---|\n"
        "| **Fall** | Welcher Vorgang? | Antragsnummer, Bestellnummer |\n"
        "| **Schritt** | Was ist passiert? | „Antrag geprüft“ |\n"
        "| **Zeit** | Wann ist es passiert? | 2026-01-15 09:30 |\n"
    )
    st.stop()

# ------------------------------------------------------------------ Seitenleiste: Spalten
st.sidebar.subheader("2. Spalten zuordnen")
vorschlag = vorschlag_spalten(df)
alle = list(df.columns)
keine = "— keine —"


def auswahl(label, schluessel, pflicht=True):
    optionen = alle if pflicht else [keine] + alle
    v = vorschlag.get(schluessel)
    index = optionen.index(v) if v in optionen else 0
    wert = st.sidebar.selectbox(label, optionen, index=index)
    return None if wert == keine else wert


sp_dict = {
    "fall": auswahl("Fall (Case ID)", "fall"),
    "schritt": auswahl("Schritt (Activity)", "schritt"),
    "zeit": auswahl("Zeit (Timestamp)", "zeit"),
    "ressource": auswahl("Mitarbeiter (optional)", "ressource", pflicht=False),
    "lifecycle": auswahl("Lifecycle (optional)", "lifecycle", pflicht=False),
}

lifecycle_werte = None
if sp_dict["lifecycle"]:
    werte = sorted(df[sp_dict["lifecycle"]].dropna().astype(str).unique())
    standard = ["complete"] if "complete" in werte else werte
    lifecycle_werte = st.sidebar.multiselect(
        "Nur diese Lifecycle-Werte nutzen", werte, default=standard,
        help="Viele Systeme speichern Start und Ende eines Schritts getrennt. "
             "Mit „complete“ zählt jeder Schritt einmal.")

if len({sp_dict["fall"], sp_dict["schritt"], sp_dict["zeit"]}) < 3:
    st.error("Fall, Schritt und Zeit müssen drei verschiedene Spalten sein.")
    st.stop()

log, info, faelle, k = analysiere(df, sp_dict, tuple(lifecycle_werte) if lifecycle_werte else None)
if log.empty:
    st.error("Nach der Zuordnung bleiben keine gültigen Zeilen übrig. Prüfe die Spalten.")
    st.stop()

# ------------------------------------------------------------------ Seitenleiste: Kosten
st.sidebar.subheader("3. Kostenannahmen")
stundensatz = st.sidebar.number_input("Stundensatz Mitarbeiter (€)", 10.0, 300.0, 45.0, 5.0)
minuten = st.sidebar.number_input("Minuten pro wiederholtem Schritt", 1.0, 240.0, 10.0, 1.0)

sb = steckbrief(log)
jahre = max((sb["bis"] - sb["von"]).days / 365, 1 / 365)

# ------------------------------------------------------------------ Hauptbereich
st.title("Process-Mining-Analyse")
c = st.columns(5)
c[0].metric("Fälle", zahl(sb["faelle"]))
c[1].metric("Events", zahl(sb["events"]))
c[2].metric("Verschiedene Schritte", zahl(sb["schritte"]))
c[3].metric("Durchlaufzeit (Median)", f"{zahl(faelle['dauer_tage'].median(), 1)} Tage")
monate = max(round((sb["bis"] - sb["von"]).days / 30.4), 1)
c[4].metric("Zeitraum", f"{monate} Monate", help=f"{sb['von']:%d.%m.%Y} bis {sb['bis']:%d.%m.%Y}")

tabs = st.tabs(["📋 Datenqualität", "🗺️ Prozesslandkarte", "🔀 Varianten",
                "⏱️ Durchlaufzeiten", "🚧 Engpässe", "🔁 Schleifen & Kosten", "👥 Mitarbeiter"])

# --- Datenqualität
with tabs[0]:
    st.subheader("Steckbrief")
    a, b = st.columns(2)
    a.markdown(
        f"- **Zeilen im Original:** {zahl(info['zeilen_original'])}\n"
        f"- **Durch Lifecycle-Filter entfernt:** {zahl(info['durch_filter_entfernt'])}\n"
        f"- **Unvollständig (Fall/Schritt/Zeit fehlt), entfernt:** {zahl(info['unvollstaendig_entfernt'])}\n"
        f"- **Genutzte Events:** {zahl(info['zeilen_genutzt'])}\n"
        f"- **Events pro Fall:** Median {zahl(sb['events_pro_fall_median'])}, Maximum {zahl(sb['events_pro_fall_max'])}\n"
        + (f"- **Mitarbeiter:** {zahl(sb['ressourcen'])}\n" if sb["ressourcen"] else "")
    )
    b.markdown("**Fehlende Werte je Spalte (Original)**")
    b.dataframe(fehlende_werte(df).rename(columns={"spalte": "Spalte", "fehlend_prozent": "fehlend %"}), hide_index=True, width="stretch", height=260)
    st.subheader("Wie oft kommt jeder Schritt vor?")
    haeufig = log["schritt"].value_counts().rename_axis("schritt").reset_index(name="anzahl")
    st.altair_chart(
        alt.Chart(haeufig).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
            x=alt.X("anzahl:Q", title="Anzahl"),
            y=alt.Y("schritt:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
            tooltip=["schritt", alt.Tooltip("anzahl:Q", format=",")]),
        width="stretch")

# --- Prozesslandkarte
with tabs[1]:
    st.subheader("Wie läuft der Prozess wirklich?")
    a, b = st.columns([1, 1])
    max_k = a.slider("Anzahl angezeigter Übergänge", 5, min(150, len(k)), min(25, len(k)))
    metrik = b.radio("Beschriftung der Pfeile", ["Häufigkeit", "Wartezeit (Median)"], horizontal=True)
    st.caption("Kästen = Schritte (in Klammern: Anzahl). Dicke Pfeile = häufige Übergänge.")
    st.graphviz_chart(prozesslandkarte_dot(log, k, max_k, "anzahl" if metrik == "Häufigkeit" else "warte_median_h"),
                      width="stretch")

# --- Varianten
with tabs[2]:
    st.subheader("Welche Abläufe gibt es?")
    anzahl_var = faelle["variante"].nunique()
    v = varianten(faelle, 20)
    st.markdown(f"Es gibt **{zahl(anzahl_var)} verschiedene Varianten**. "
                f"Die 10 häufigsten decken **{zahl(v['anteil_prozent'].head(10).sum(), 1)} %** der Fälle ab.")
    zeige = v.assign(dauer=v["dauer_median_tage"].map(lambda t: f"{zahl(t, 1)} Tage"))
    st.dataframe(zeige[["rang", "faelle", "anteil_prozent", "anteil_kumuliert", "dauer", "anzahl_events", "variante"]]
                 .rename(columns={"rang": "Rang", "faelle": "Fälle", "anteil_prozent": "Anteil %", "anteil_kumuliert": "kumuliert %",
                                  "dauer": "Dauer (Median)", "anzahl_events": "Schritte", "variante": "Ablauf"}),
                 hide_index=True, width="stretch")

# --- Durchlaufzeiten
with tabs[3]:
    st.subheader("Wie lange dauert ein Fall?")
    d = faelle["dauer_tage"]
    c = st.columns(4)
    c[0].metric("Median", f"{zahl(d.median(), 1)} Tage")
    c[1].metric("Durchschnitt", f"{zahl(d.mean(), 1)} Tage")
    c[2].metric("90 % sind fertig nach", f"{zahl(d.quantile(0.9), 1)} Tage")
    c[3].metric("Längster Fall", f"{zahl(d.max(), 1)} Tage")
    st.altair_chart(
        alt.Chart(faelle).mark_bar(color=BLAU, cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("dauer_tage:Q", bin=alt.Bin(maxbins=40), title="Durchlaufzeit (Tage)"),
            y=alt.Y("count():Q", title="Anzahl Fälle"),
            tooltip=[alt.Tooltip("count():Q", title="Fälle", format=",")]),
        width="stretch")
    st.markdown("**Durchlaufzeit nach Endergebnis (letzter Schritt)**")
    nach_ende = (faelle.groupby("letzter_schritt")["dauer_tage"]
                 .agg(faelle="size", median="median").sort_values("faelle", ascending=False)
                 .head(10).reset_index())
    nach_ende["median"] = nach_ende["median"].map(lambda t: f"{zahl(t, 1)} Tage")
    st.dataframe(nach_ende.rename(columns={"letzter_schritt": "Letzter Schritt", "faelle": "Fälle",
                                           "median": "Dauer (Median)"}),
                 hide_index=True, width="stretch")

# --- Engpässe
with tabs[4]:
    st.subheader("Wo geht am meisten Zeit verloren?")
    st.caption("Gesamtwartezeit = Häufigkeit × Wartezeit. Oben steht, wo sich Verbesserung am meisten lohnt.")
    e = engpaesse(k, 10)
    e["Übergang"] = e["von"] + " → " + e["nach"]
    st.altair_chart(
        alt.Chart(e).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
            x=alt.X("warte_summe_tage:Q", title="Gesamtwartezeit (Tage, alle Fälle)"),
            y=alt.Y("Übergang:N", sort="-x", title=None, axis=alt.Axis(labelLimit=420)),
            tooltip=["Übergang", alt.Tooltip("anzahl:Q", title="Anzahl", format=","),
                     alt.Tooltip("warte_median_h:Q", title="Median (h)", format=",.1f"),
                     alt.Tooltip("warte_summe_tage:Q", title="Summe (Tage)", format=",.0f")]),
        width="stretch")
    tab = e.assign(**{"Wartezeit (Median)": e["warte_median_h"].map(dauer),
                      "Gesamt (Tage)": e["warte_summe_tage"].map(lambda t: zahl(t))})
    st.dataframe(tab[["Übergang", "anzahl", "Wartezeit (Median)", "Gesamt (Tage)"]]
                 .rename(columns={"anzahl": "Anzahl"}), hide_index=True, width="stretch")

# --- Schleifen & Kosten
with tabs[5]:
    st.subheader("Wo wird doppelt gearbeitet?")
    st.caption("Ein Schritt, der im selben Fall mehrfach vorkommt, ist eine Wiederholung. "
               "Prüfe fachlich, ob sie gewollt ist (z. B. mehrere Angebote) oder echte Nacharbeit.")
    gleich = gleichzeitige_schritte(log)
    doppelt = set(gleich["nach"])  # zweiter schritt eines paars = selber vorgang
    s = kosten_schleifen(schleifen(log), minuten, stundensatz, jahre)
    s = s[~s["schritt"].isin(doppelt)]
    if doppelt:
        st.caption("Nicht doppelt gezählt (wird immer direkt zusammen mit dem vorigen Schritt protokolliert): "
                   + ", ".join(f"„{n}“" for n in sorted(doppelt)))
    if s.empty:
        st.success("Keine Wiederholungen gefunden.")
    else:
        gesamt = s["kosten_eur_pro_jahr"].sum()
        c = st.columns(3)
        c[0].metric("Zusätzliche Ausführungen", zahl(s["zusaetzliche_ausfuehrungen"].sum()))
        c[1].metric("Arbeitsstunden", zahl(s["stunden"].sum()))
        c[2].metric("Kosten pro Jahr (Annahme)", f"{zahl(gesamt)} €")
        s["stunden"] = s["stunden"].round(0)
        st.dataframe(
            s.head(15)[["schritt", "faelle_mit_wiederholung", "anteil_faelle_prozent",
                        "zusaetzliche_ausfuehrungen", "stunden", "kosten_eur_pro_jahr"]]
            .rename(columns={"schritt": "Schritt", "faelle_mit_wiederholung": "Fälle mit Wiederholung",
                             "anteil_faelle_prozent": "Anteil Fälle %", "zusaetzliche_ausfuehrungen": "Zusätzliche Ausführungen",
                             "stunden": "Stunden", "kosten_eur_pro_jahr": "€ pro Jahr"}),
            hide_index=True, width="stretch")
        st.caption(f"Annahmen: {zahl(minuten)} Minuten pro Wiederholung, {zahl(stundensatz)} € pro Stunde, "
                   f"hochgerechnet auf ein Jahr (Datensatz umfasst {zahl(jahre, 1)} Jahre).")

# --- Mitarbeiter
with tabs[6]:
    st.subheader("Bei wem kommt ein Schritt besonders oft vor?")
    if "ressource" not in log:
        st.info("Dafür links unter „Mitarbeiter (optional)“ eine Spalte auswählen.")
    else:
        st.caption("Hilft, Ursachen zu finden – z. B. ob ein Problem bei allen auftritt oder nur bei wenigen. "
                   "Es geht um den Prozess (Schulung, Technik), nicht darum, Personen zu bewerten.")
        haeufig = log["schritt"].value_counts().index.tolist()
        wahl = st.selectbox("Schritt auswählen", haeufig, index=len(haeufig) - 1)
        r = schritt_je_ressource(log, wahl)
        if r.empty:
            st.info("Zu wenige Fälle pro Mitarbeiter.")
        else:
            schnitt = r["mit_schritt"].sum() / r["faelle"].sum() * 100
            st.markdown(f"Im Durchschnitt enthalten **{zahl(schnitt, 1)} %** der Fälle den Schritt „{wahl}“.")
            st.altair_chart(
                alt.Chart(r.head(25)).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
                    x=alt.X("anteil_prozent:Q", title=f"Anteil der Fälle mit „{wahl}“ (%)"),
                    y=alt.Y("ressource:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
                    tooltip=[alt.Tooltip("ressource", title="Mitarbeiter"), alt.Tooltip("faelle:Q", title="Fälle"),
                             alt.Tooltip("mit_schritt:Q", title="davon mit Schritt"),
                             alt.Tooltip("anteil_prozent:Q", title="Anteil %")]),
                width="stretch")
