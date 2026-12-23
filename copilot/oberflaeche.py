"""Seiten des Prozess-Copilots (werden von copilot_app.py in der Navigation angezeigt)."""
import json
import os
import time
from dataclasses import asdict
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from pmtool import (Spalten, lade_datei, vorschlag_spalten, fall_tabelle, varianten, kanten, engpaesse,
                    schleifen, kosten_schleifen, prozesslandkarte_dot, schritt_je_ressource, steckbrief)
from pmtool.erkenntnisse import (fall_ergebnis, ergebnis_tabelle, fristen, gleichzeitige_schritte,
                                 fall_merkmale, merkmal_vergleich)
from pmtool.live import end_schritte_vorschlag, fall_status, wartezeit_profil, warnungen
from pmtool.datenbank import teste_verbindung, lade_aus_datenbank
from copilot import projekte
from copilot.projekte import Projekt
from copilot.prognose import wochenreihe, prognose_tabelle
from copilot.benachrichtigung import (kennzahlen, wochenbericht, speichere_bericht, sende_email,
                                      email_bereit, stichtag)


BLAU, ORANGE, ROT = "#257de0", "#f39c12", "#d64545"


def de(x, n=0):
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def dauer(h):
    if pd.isna(h):
        return "–"
    return f"{de(h * 60)} min" if h < 1 else f"{de(h, 1)} h" if h < 48 else f"{de(h / 24, 1)} Tage"


# ====================================================================== Daten (mit Zwischenspeicher)
@st.cache_data(ttl=300, show_spinner="Daten werden geladen …")
def lade_projekt_daten(projekt_json: str, stand):
    p = Projekt(**json.loads(projekt_json))
    df = projekte.rohdaten(p)
    log, info = projekte.event_log(p, df)
    return df, log, info


def aktuelles_projekt() -> Projekt | None:
    name = st.session_state.get("projekt")
    if name and name in projekte.alle():
        return projekte.laden(name)
    return None


def daten(p: Projekt):
    pfad = p.datei_pfad()
    stand = pfad.stat().st_mtime if (p.quelle == "datei" and pfad and pfad.exists()) else st.session_state.get("neu_laden", 0)
    return lade_projekt_daten(json.dumps(asdict(p)), stand)


def braucht_projekt() -> tuple[Projekt, pd.DataFrame, pd.DataFrame, dict]:
    p = aktuelles_projekt()
    if p is None:
        st.info("Wähle links ein Projekt oder lege unter **⚙️ Projekt einrichten** eines an.")
        st.stop()
    try:
        df, log, info = daten(p)
    except Exception as fehler:  # noqa: BLE001 – Fehler soll sichtbar sein, nicht abstürzen
        st.error(f"Daten konnten nicht geladen werden: {fehler}")
        st.stop()
    if log.empty:
        st.error("Keine gültigen Zeilen – bitte die Spalten im Projekt prüfen.")
        st.stop()
    return p, df, log, info


def standard_echtzeit(log) -> bool:
    """Echte Uhrzeit nur, wenn die Daten aktuell sind (letztes Ereignis höchstens 3 Tage alt)."""
    return (pd.Timestamp.now().tz_localize(log["zeit"].dt.tz) - log["zeit"].max()).days <= 3


# ====================================================================== Seiten
def seite_uebersicht():
    st.title("🧭 Prozess-Copilot")
    p = aktuelles_projekt()
    if p is None:
        st.markdown("Der Prozess-Copilot analysiert Abläufe aus den Daten einer Firma, warnt bei hängenden Fällen, "
                    "sagt die Arbeitslast voraus und lässt ein KI-Beraterteam Verbesserungen vorschlagen – "
                    "**lokal und kostenlos**.")
        st.subheader("Loslegen")
        a, b = st.columns(2)
        if a.button("📚 Beispiel „LernWerk Nachhilfe“ anlegen", type="primary", width="stretch"):
            with st.spinner("Beispiel-Datenbank wird erzeugt …"):
                st.session_state["projekt"] = projekte.beispiel_lernwerk().name
            st.rerun()
        if b.button("🏦 Beispiel „Bank Kreditanträge“ anlegen (BPI 2017)", width="stretch"):
            with st.spinner("Datensatz wird vorbereitet (1–3 Minuten) …"):
                bank = projekte.beispiel_bank()
            if bank:
                st.session_state["projekt"] = bank.name
                st.rerun()
            st.error("BPI-Datensatz fehlt in data/raw/.")
        st.caption("Oder links unter **⚙️ Projekt einrichten** eigene Daten anbinden.")
        return

    p, df, log, info = braucht_projekt()
    echt = standard_echtzeit(log)
    k = kennzahlen(p, log, echt)
    st.subheader(p.name)
    if p.beschreibung:
        st.caption(p.beschreibung)
    c = st.columns(5)
    c[0].metric("Fälle gesamt", de(k["steckbrief"]["faelle"]))
    c[1].metric("Offen", de(k["offen"]))
    c[2].metric("Warnungen", de(len(k["warnungen"])), delta=f"{k['kritisch']} kritisch" if k["kritisch"] else None,
                delta_color="inverse")
    c[3].metric("Durchlaufzeit (Median)", f"{de(k['durchlauf_median'], 1)} Tage")
    if k["prognose"] is not None:
        t = k["prognose"]
        c[4].metric("Neue Fälle nächste Woche", f"≈ {de(t['neu_erwartet'].iloc[0])}",
                    help=f"Spanne {de(t['neu_unten'].iloc[0])}–{de(t['neu_oben'].iloc[0])}, Methode: {k['prognose_info']['methode']}")
    st.caption(f"Stand: {k['jetzt']:%d.%m.%Y %H:%M}" + ("" if echt else " (Ende der Daten – Beispiel- bzw. ältere Daten)"))

    a, b = st.columns(2)
    with a:
        st.markdown("#### 🚨 Dringend")
        if k["warnungen"].empty:
            st.success("Keine Fälle, die länger warten als üblich.")
        else:
            for _, r in k["warnungen"].head(5).iterrows():
                st.markdown(f"- **{r['stufe']}** · Fall `{r['fall']}` steht seit {dauer(r['wartet_seit_h'])} bei „{r['letzter_schritt']}“")
    with b:
        st.markdown("#### 🚧 Größte Engpässe")
        for _, r in k["engpaesse"].iterrows():
            st.markdown(f"- {r['von']} → {r['nach']}: {de(r['anzahl'])}×, Median {dauer(r['warte_median_h'])}")


def seite_einrichten():
    st.title("⚙️ Projekt einrichten")
    alt_p = aktuelles_projekt()
    modus = st.radio("Was möchtest du tun?", ["Neues Projekt", "Aktuelles Projekt bearbeiten"] if alt_p else ["Neues Projekt"],
                     horizontal=True)
    p = alt_p if (modus != "Neues Projekt" and alt_p) else Projekt(name="")

    st.subheader("1. Name")
    name = st.text_input("Projektname", p.name, placeholder="z. B. Musterpraxis – Terminablauf")
    beschreibung = st.text_area("Kurze Beschreibung (optional)", p.beschreibung, height=70)

    st.subheader("2. Datenquelle")
    quelle = st.radio("Woher kommen die Daten?", ["datei", "datenbank"], index=0 if p.quelle == "datei" else 1,
                      format_func={"datei": "📄 Datei (CSV, Excel, XES, Parquet)", "datenbank": "🗄️ Datenbank (nur lesend)"}.get,
                      horizontal=True)
    vorschau, upload, db_url, sql = None, None, p.db_url, p.sql
    if quelle == "datei":
        upload = st.file_uploader("Event Log hochladen", type=["csv", "xlsx", "xls", "parquet", "xes", "gz"])
        if upload is not None:
            import io
            vorschau = lade_datei(io.BytesIO(upload.getvalue()), upload.name)
        elif p.quelle == "datei" and p.datei_pfad() and p.datei_pfad().exists():
            vorschau = projekte.rohdaten(p)
            st.caption(f"Aktuelle Datei: {p.datei_pfad().name}")
    else:
        st.caption("Passwort nie hier eintragen. Stattdessen `env:PM_DB_URL` schreiben und die Verbindung "
                   "vor dem Start als Umgebungsvariable setzen. Nur einen Datenbank-Nutzer mit Leserechten verwenden.")
        db_url = st.text_input("Verbindung", p.db_url or "env:PM_DB_URL")
        sql = st.text_area("SQL-Abfrage (muss Fall, Schritt und Zeit liefern)", p.sql or
                           "SELECT auftrag_id AS fall, 'Bestellt' AS schritt, bestellt_am AS zeit FROM auftraege\n"
                           "UNION ALL\nSELECT auftrag_id, 'Versendet', versendet_am FROM versand", height=200)
        if st.button("Verbindung testen und Vorschau laden"):
            try:
                url = Projekt(name="x", db_url=db_url).echte_db_url()
                ok, text = teste_verbindung(url)
                (st.success if ok else st.error)(text)
                if ok:
                    st.session_state["db_vorschau"] = lade_aus_datenbank(url, sql)
            except Exception as fehler:  # noqa: BLE001
                st.error(str(fehler))
        vorschau = st.session_state.get("db_vorschau")
        if vorschau is None and p.quelle == "datenbank" and p.db_url:
            try:
                vorschau = projekte.rohdaten(p)
            except Exception:  # noqa: BLE001
                vorschau = None

    if vorschau is None:
        st.info("Lade Daten hoch bzw. teste die Datenbank-Verbindung, dann geht es weiter.")
        return
    st.dataframe(vorschau.head(8), width="stretch")
    st.caption(f"{de(len(vorschau))} Zeilen, {len(vorschau.columns)} Spalten")

    st.subheader("3. Spalten zuordnen")
    spalten_liste = list(vorschau.columns)
    v = p.spalten or vorschlag_spalten(vorschau)
    keine = "— keine —"

    def wahl(label, key, pflicht=True):
        opt = spalten_liste if pflicht else [keine] + spalten_liste
        w = v.get(key)
        return st.selectbox(label, opt, index=opt.index(w) if w in opt else 0, key=f"sp_{key}")

    c = st.columns(5)
    with c[0]:
        fall = wahl("Fall", "fall")
    with c[1]:
        schritt = wahl("Schritt", "schritt")
    with c[2]:
        zeit = wahl("Zeit", "zeit")
    with c[3]:
        ressource = wahl("Mitarbeiter", "ressource", False)
    with c[4]:
        lifecycle = wahl("Lifecycle", "lifecycle", False)
    ressource = None if ressource == keine else ressource
    lifecycle = None if lifecycle == keine else lifecycle
    if len({fall, schritt, zeit}) < 3:
        st.error("Fall, Schritt und Zeit müssen verschiedene Spalten sein.")
        return
    lc = []
    if lifecycle:
        werte = sorted(vorschau[lifecycle].dropna().astype(str).unique())
        lc = st.multiselect("Nur diese Lifecycle-Werte", werte, p.lifecycle_werte or (["complete"] if "complete" in werte else werte))

    st.subheader("4. Prozess beschreiben")
    from pmtool import vorbereiten
    log, _ = vorbereiten(vorschau, Spalten(fall, schritt, zeit, ressource, lifecycle), lc or None)
    schritte = sorted(log["schritt"].unique())
    end_v = p.end_schritte or [s for s in end_schritte_vorschlag(log) if s in schritte]
    ende = st.multiselect("End-Schritte: danach ist ein Fall abgeschlossen", schritte, [s for s in end_v if s in schritte])
    ergebnis = st.multiselect("Ergebnis-Schritte (Reihenfolge = Vorrang), z. B. Bezahlt, Storniert", schritte,
                              [s for s in (p.ergebnis_schritte or ende) if s in schritte])

    st.subheader("5. Annahmen, KI und Benachrichtigung")
    c = st.columns(4)
    minuten = c[0].number_input("Minuten pro manuellem Schritt", 1.0, 240.0, float(p.minuten_pro_ausfuehrung), 1.0)
    satz = c[1].number_input("Stundensatz (€)", 10.0, 300.0, float(p.stundensatz_eur), 5.0)
    anbieter = c[2].selectbox("KI-Anbieter", ["ollama", "anthropic", "openai", "attrappe"],
                              ["ollama", "anthropic", "openai", "attrappe"].index(p.ki_anbieter))
    modell = c[3].text_input("KI-Modell (leer = Standard)", p.ki_modell)
    email = st.text_input("E-Mail für Wochenbericht (optional)", p.email_an)

    if st.button("💾 Projekt speichern", type="primary", disabled=not name.strip()):
        neu = Projekt(name=name.strip(), beschreibung=beschreibung, quelle=quelle,
                      datei=p.datei if quelle == "datei" else None, db_url=db_url if quelle == "datenbank" else None,
                      sql=sql if quelle == "datenbank" else None,
                      spalten={"fall": fall, "schritt": schritt, "zeit": zeit, "ressource": ressource, "lifecycle": lifecycle},
                      lifecycle_werte=lc, ergebnis_schritte=ergebnis, end_schritte=ende,
                      minuten_pro_ausfuehrung=minuten, stundensatz_eur=satz, ki_anbieter=anbieter, ki_modell=modell,
                      email_an=email)
        if quelle == "datei" and upload is not None:
            neu.ordner.mkdir(parents=True, exist_ok=True)
            endung = "".join(Path(upload.name).suffixes[-2:]) if upload.name.endswith(".gz") else Path(upload.name).suffix
            (neu.ordner / f"daten{endung}").write_bytes(upload.getvalue())
            neu.datei = f"daten{endung}"
        projekte.speichern(neu)
        st.session_state["projekt"] = neu.name
        st.session_state.pop("db_vorschau", None)
        st.success(f"Gespeichert: {neu.name}")


def seite_analyse():
    p, df, log, info = braucht_projekt()
    st.title(f"📊 Analyse · {p.name}")
    faelle = fall_tabelle(log)
    sb = steckbrief(log)
    jahre = max((sb["bis"] - sb["von"]).days / 365, 1 / 365)
    k = kanten(log)
    tabs = st.tabs(["🗺️ Prozesslandkarte", "🔀 Varianten", "🚧 Engpässe & Fristen", "🔁 Nacharbeit & Kosten",
                    "🎯 Ergebnisse & Merkmale", "👥 Mitarbeiter", "📋 Datenqualität"])
    with tabs[0]:
        a, b = st.columns(2)
        n = a.slider("Angezeigte Übergänge", 5, max(6, min(120, len(k))), min(25, len(k)))
        metrik = b.radio("Pfeile beschriften mit", ["Häufigkeit", "Wartezeit (Median)"], horizontal=True)
        st.graphviz_chart(prozesslandkarte_dot(log, k, n, "anzahl" if metrik == "Häufigkeit" else "warte_median_h"),
                          width="stretch")
    with tabs[1]:
        v = varianten(faelle, 15)
        st.markdown(f"**{de(faelle['variante'].nunique())} Varianten** – die 10 häufigsten decken "
                    f"**{de(v['anteil_prozent'].head(10).sum(), 1)} %** der Fälle ab.")
        st.dataframe(v.assign(dauer=v["dauer_median_tage"].map(lambda t: f"{de(t, 1)} Tage"))
                     [["rang", "faelle", "anteil_prozent", "dauer", "variante"]]
                     .rename(columns={"rang": "Rang", "faelle": "Fälle", "anteil_prozent": "Anteil %",
                                      "dauer": "Dauer (Median)", "variante": "Ablauf"}), hide_index=True, width="stretch")
    with tabs[2]:
        e = engpaesse(k, 10, min_anzahl=5)
        e["Übergang"] = e["von"] + " → " + e["nach"]
        st.altair_chart(alt.Chart(e).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
            x=alt.X("warte_summe_tage:Q", title="Gesamtwartezeit (Tage, alle Fälle)"),
            y=alt.Y("Übergang:N", sort="-x", title=None, axis=alt.Axis(labelLimit=400)),
            tooltip=["Übergang", "anzahl", alt.Tooltip("warte_median_h:Q", format=",.1f")]), width="stretch")
        fr = fristen(log, min_anzahl=20)
        st.markdown("**Feste Fristen / Automatik** – Wartezeiten, die fast immer gleich lang sind. "
                    "Nicht als „langsame Mitarbeiter“ deuten!")
        if fr.empty:
            st.caption("Keine gefunden.")
        else:
            st.dataframe(fr.rename(columns={"von": "Von", "nach": "Nach", "anzahl": "Anzahl", "frist_tage": "Frist (Tage)",
                                            "anteil_an_frist_prozent": "Anteil an Frist %", "haupt_ressource": "Ausgeführt von",
                                            "haupt_ressource_prozent": "davon %"}), hide_index=True, width="stretch")
    with tabs[3]:
        gl = gleichzeitige_schritte(log)
        doppelt = set(gl["nach"])
        s = kosten_schleifen(schleifen(log), p.minuten_pro_ausfuehrung, p.stundensatz_eur, jahre)
        s = s[~s["schritt"].isin(doppelt)]
        st.markdown("**Wiederholte Schritte** (im selben Fall mehrfach)")
        if s.empty:
            st.caption("Keine Wiederholungen.")
        else:
            st.dataframe(s[["schritt", "faelle_mit_wiederholung", "anteil_faelle_prozent", "zusaetzliche_ausfuehrungen",
                            "kosten_eur_pro_jahr"]].rename(columns={"schritt": "Schritt", "faelle_mit_wiederholung": "Fälle",
                            "anteil_faelle_prozent": "Anteil %", "zusaetzliche_ausfuehrungen": "Zusätzlich",
                            "kosten_eur_pro_jahr": "€ pro Jahr"}), hide_index=True, width="stretch")
        anteil = (log.groupby("schritt")["fall"].nunique() / sb["faelle"] * 100).round(1)
        sonder = anteil[(anteil >= 2) & (anteil <= 35)].sort_values(ascending=False)
        st.markdown("**Sonderschritte** (kommen nur in einem Teil der Fälle vor – oft Korrekturen oder Nachträge)")
        st.dataframe(pd.DataFrame({"Schritt": sonder.index, "Anteil der Fälle %": sonder.values,
                                   "€ pro Jahr (falls manuell)": [round((log["schritt"] == x).sum() * p.minuten_pro_ausfuehrung
                                                                        / 60 * p.stundensatz_eur / jahre) for x in sonder.index]}),
                     hide_index=True, width="stretch")
        st.caption(f"Annahmen: {de(p.minuten_pro_ausfuehrung)} Min. pro Schritt, {de(p.stundensatz_eur)} €/h – im Projekt änderbar.")
    with tabs[4]:
        if not p.ergebnis_schritte:
            st.info("Im Projekt Ergebnis-Schritte festlegen (⚙️ Projekt einrichten).")
        else:
            erg = fall_ergebnis(log, p.ergebnis_schritte)
            t = ergebnis_tabelle(faelle, erg)
            st.dataframe(t.rename(columns={"ergebnis": "Ergebnis", "faelle": "Fälle", "dauer_median_tage": "Dauer (Median, Tage)",
                                           "anteil_prozent": "Anteil %"}).round(1), hide_index=True, width="stretch")
            weg = [c for c in [p.spalten.get("schritt"), p.spalten.get("zeit"), p.spalten.get("ressource"),
                               p.spalten.get("lifecycle")] if c]
            m = fall_merkmale(df, p.spalten["fall"], weg)
            if len(m.columns) > 1:
                vg = merkmal_vergleich(faelle, m, erg, min_faelle=min(30, max(5, sb["faelle"] // 20)))
                if not vg.empty:
                    wahl = st.selectbox("Merkmal vergleichen", sorted(vg["merkmal"].unique()))
                    st.dataframe(vg[vg["merkmal"] == wahl].drop(columns=["merkmal", "spreizung_tage"]).round(1),
                                 hide_index=True, width="stretch")
                    st.caption("Unterschiede zeigen Zusammenhänge, keine bewiesenen Ursachen.")
    with tabs[5]:
        if "ressource" not in log:
            st.info("Im Projekt eine Mitarbeiter-Spalte zuordnen.")
        else:
            st.caption("Hilft, Ursachen zu finden (Schulung, Technik) – nicht, um Personen zu bewerten.")
            haeufig = log["schritt"].value_counts().index.tolist()
            vorwahl = sonder.index[0] if len(sonder) else haeufig[-1]
            wahl = st.selectbox("Schritt", haeufig, haeufig.index(vorwahl))
            r = schritt_je_ressource(log, wahl, min_faelle=5)
            if not r.empty:
                st.altair_chart(alt.Chart(r.head(25)).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
                    x=alt.X("anteil_prozent:Q", title=f"Anteil der Fälle mit „{wahl}“ (%)"),
                    y=alt.Y("ressource:N", sort="-x", title=None),
                    tooltip=["ressource", "faelle", "mit_schritt", "anteil_prozent"]), width="stretch")
    with tabs[6]:
        st.markdown(f"- Zeilen im Original: **{de(info['zeilen_original'])}**\n"
                    f"- Durch Lifecycle-Filter entfernt: {de(info['durch_filter_entfernt'])}\n"
                    f"- Unvollständig (Fall/Schritt/Zeit fehlt): {de(info['unvollstaendig_entfernt'])}\n"
                    f"- Genutzt: **{de(info['zeilen_genutzt'])}** Ereignisse in {de(sb['faelle'])} Fällen, "
                    f"{sb['von']:%d.%m.%Y} bis {sb['bis']:%d.%m.%Y}")


def seite_monitor():
    p, df, log, info = braucht_projekt()
    st.title(f"🚨 Monitor · {p.name}")
    a, b, c = st.columns([2, 2, 1])
    echt = a.toggle("Echte Uhrzeit als „jetzt“", standard_echtzeit(log),
                    help="Aus: „jetzt“ = letztes Ereignis in den Daten (für Beispiel- oder alte Daten).")
    faktor = b.slider("Empfindlichkeit (Grenze × Faktor)", 0.5, 3.0, 1.0, 0.25,
                      help="Grenze = 90 % der bisherigen Wartezeiten nach diesem Schritt. Größer = weniger Warnungen.")
    if c.button("🔄 Neu laden"):
        st.session_state["neu_laden"] = time.time()
        st.cache_data.clear()
        st.rerun()
    if not p.end_schritte:
        st.warning("Im Projekt End-Schritte festlegen – sonst gelten alle Fälle als offen.")
    jetzt = stichtag(log, echt)
    status = fall_status(log, p.end_schritte, jetzt)
    w = warnungen(status, wartezeit_profil(log), faktor)
    offen = status[status["offen"]]
    k = st.columns(4)
    k[0].metric("Offene Fälle", de(len(offen)))
    k[1].metric("Warnungen", de(len(w)))
    k[2].metric("Kritisch", de(int((w["stufe"] == "Kritisch").sum()) if not w.empty else 0))
    k[3].metric("Stand", f"{jetzt:%d.%m. %H:%M}")
    t = st.tabs(["⚠️ Warnungen", "📋 Wo stehen die offenen Fälle?", "📈 Verlauf"])
    with t[0]:
        if w.empty:
            st.success("Alles im üblichen Rahmen.")
        else:
            zeige = w.assign(wartet=w["wartet_seit_h"].map(dauer), grenze=w["grenze_h"].map(dauer),
                             ueblich=w["median_h"].map(dauer))
            spalten = ["stufe", "fall", "letzter_schritt", "wartet", "ueblich", "grenze"] + \
                      (["letzte_ressource"] if "letzte_ressource" in w else [])
            st.dataframe(zeige[spalten].rename(columns={"stufe": "Stufe", "fall": "Fall", "letzter_schritt": "Steht bei",
                         "wartet": "Wartet seit", "ueblich": "Üblich (Median)", "grenze": "Grenze",
                         "letzte_ressource": "Zuletzt bearbeitet von"}), hide_index=True, width="stretch")
            st.download_button("Als CSV herunterladen", zeige[spalten].to_csv(index=False, sep=";").encode("utf-8-sig"),
                               "warnungen.csv", "text/csv")
    with t[1]:
        if offen.empty:
            st.info("Keine offenen Fälle.")
        else:
            wo = offen.groupby("letzter_schritt").agg(faelle=("fall", "size"),
                                                      wartet_median_h=("wartet_seit_h", "median")).reset_index()
            st.altair_chart(alt.Chart(wo).mark_bar(color=BLAU, cornerRadiusEnd=4).encode(
                x=alt.X("faelle:Q", title="Offene Fälle"), y=alt.Y("letzter_schritt:N", sort="-x", title="Steht bei"),
                tooltip=["letzter_schritt", "faelle", alt.Tooltip("wartet_median_h:Q", format=",.0f")]), width="stretch")
    with t[2]:
        wr = wochenreihe(log, p.end_schritte).melt("woche", var_name="art", value_name="faelle")
        st.altair_chart(alt.Chart(wr).mark_line(point=True).encode(
            x=alt.X("woche:T", title="Woche"), y=alt.Y("faelle:Q", title="Fälle"),
            color=alt.Color("art:N", title=None, scale=alt.Scale(range=[BLAU, ORANGE]))), width="stretch")
        st.caption("Liegt „neu“ dauerhaft über „abgeschlossen“, wächst der Rückstand.")


def seite_prognose():
    p, df, log, info = braucht_projekt()
    st.title(f"🔮 Prognose · {p.name}")
    wochen = st.slider("Wie viele Wochen vorhersagen?", 2, 16, 8)
    wr = wochenreihe(log, p.end_schritte)
    try:
        t, neu, ab = prognose_tabelle(wr, wochen)
    except ValueError as fehler:
        st.warning(str(fehler))
        return
    c = st.columns(3)
    c[0].metric("Neue Fälle nächste Woche", f"≈ {de(t['neu_erwartet'].iloc[0])}",
                help=f"80 %-Spanne: {de(t['neu_unten'].iloc[0])} bis {de(t['neu_oben'].iloc[0])}")
    c[1].metric(f"Neue Fälle in {wochen} Wochen", f"≈ {de(t['neu_erwartet'].sum())}")
    c[2].metric("Rückstand am Ende", f"{'+' if t['rueckstand_veraenderung'].iloc[-1] >= 0 else ''}"
                f"{de(t['rueckstand_veraenderung'].iloc[-1])}", help="Erwartete Veränderung der offenen Fälle")
    hist = wr[["woche", "neu"]].assign(art="bisher")
    vor = t[["woche", "neu_erwartet", "neu_unten", "neu_oben"]]
    band = alt.Chart(vor).mark_area(opacity=0.2, color=ORANGE).encode(x="woche:T", y="neu_unten:Q", y2="neu_oben:Q")
    linie_v = alt.Chart(vor).mark_line(color=ORANGE, strokeDash=[6, 4], point=True).encode(
        x="woche:T", y=alt.Y("neu_erwartet:Q", title="Neue Fälle pro Woche"))
    linie_h = alt.Chart(hist).mark_line(color=BLAU, point=True).encode(x=alt.X("woche:T", title="Woche"), y="neu:Q")
    st.altair_chart(band + linie_h + linie_v, width="stretch")
    st.markdown(f"**Methode:** {neu['methode']} – gewählt, weil sie im Rückblick-Test den kleineren Fehler hatte "
                f"({', '.join(f'{k}: ±{de(v, 1)}' for k, v in neu['fehler_je_methode'].items())} Fälle pro Woche). "
                "Die Fläche zeigt die Spanne, in der die Werte mit ca. 80 % Wahrscheinlichkeit liegen.")
    st.dataframe(t.rename(columns={"woche": "Woche", "neu_erwartet": "Neu (erwartet)", "neu_unten": "Neu min",
                                   "neu_oben": "Neu max", "abgeschlossen_erwartet": "Abgeschlossen (erwartet)",
                                   "rueckstand_veraenderung": "Rückstand +/-"}), hide_index=True, width="stretch")
    st.caption("Ferien, Feiertage und Sonderaktionen kennt das Modell nicht – Prognose immer mit gesundem Menschenverstand lesen.")


def seite_berater():
    from agents.fakten import erstelle_faktenblatt
    from agents.modell import Modell, ModellFehler
    from agents.team import BeraterTeam
    from agents.bericht import bericht_markdown
    p, df, log, info = braucht_projekt()
    st.title(f"🤖 KI-Beraterteam · {p.name}")
    st.markdown("Python berechnet das **Faktenblatt** → **Analyse-Agent** → **Ursachen-Agent** → **Empfehlungs-Agent** "
                "→ Prüfung durch Code → **Kontroll-Agent** (schickt bei Fehlern zur Überarbeitung zurück).")
    c = st.columns(3)
    anbieter = c[0].selectbox("Anbieter", ["ollama", "anthropic", "openai", "attrappe"],
                              ["ollama", "anthropic", "openai", "attrappe"].index(p.ki_anbieter),
                              format_func={"ollama": "Ollama (lokal, kostenlos)", "anthropic": "Claude (Cloud)",
                                           "openai": "OpenAI-kompatibel", "attrappe": "Attrappe (Test)"}.get)
    modellname = c[1].text_input("Modell (leer = Standard)", p.ki_modell)
    runden = c[2].slider("Max. Überarbeitungen", 0, 3, 2)
    if anbieter in ("anthropic", "openai"):
        env = "ANTHROPIC_API_KEY" if anbieter == "anthropic" else "PM_KI_KEY"
        if not os.getenv(env):
            key = st.text_input(f"API-Schlüssel ({env}) – nur für diese Sitzung", type="password")
            if key:
                os.environ[env] = key
        st.warning("Cloud: das Faktenblatt (nur Kennzahlen, keine Rohdaten) wird an den Anbieter gesendet.")

    fb = erstelle_faktenblatt(df, p.spalten_obj(), p.name, p.lifecycle_werte or None, p.ergebnis_schritte or None,
                              p.minuten_pro_ausfuehrung, p.stundensatz_eur)
    with st.expander(f"📋 Faktenblatt ({len(fb.fakten)} Fakten)"):
        st.dataframe(pd.DataFrame([{"ID": f.id, "Art": f.kategorie, "Fakt": f.text} for f in fb.fakten]),
                     hide_index=True, width="stretch")
    if st.button("▶️ Beraterteam starten", type="primary"):
        try:
            modell = Modell(anbieter, modellname or None)
        except ValueError as fehler:
            st.error(str(fehler))
            st.stop()
        with st.status(f"Beraterteam arbeitet mit {modell} …", expanded=True) as status:
            try:
                e = BeraterTeam(modell, runden, fortschritt=st.write).starte(fb)
            except (ModellFehler, RuntimeError) as fehler:
                status.update(label="Fehler", state="error")
                st.error(str(fehler))
                if anbieter == "ollama":
                    st.info(f"Läuft die Ollama-App? Modell geladen? Im Terminal: `ollama pull {modell.modell}`")
                st.stop()
            status.update(label="Fertig ✅", state="complete", expanded=False)
        md = bericht_markdown(e)
        pfad = speichere_bericht(p, md, "ki_bericht")
        st.session_state["ki"] = (md, e.protokoll, pfad)
    if "ki" in st.session_state:
        md, protokoll, pfad = st.session_state["ki"]
        t = st.tabs(["📄 Bericht", "🔎 Ablauf der Agenten"])
        with t[0]:
            st.download_button("Bericht herunterladen (Markdown)", md, Path(pfad).name)
            st.markdown(md)
        with t[1]:
            for x in protokoll:
                with st.expander(f"Runde {x['runde']} · {x['agent'].capitalize()}-Agent · {x['sekunden']} s"):
                    st.json(x["ausgabe"])


def seite_berichte():
    p, df, log, info = braucht_projekt()
    st.title(f"📨 Berichte · {p.name}")
    a, b = st.columns(2)
    with a:
        st.subheader("Wochenbericht")
        if st.button("Wochenbericht jetzt erstellen", type="primary"):
            text = wochenbericht(p, kennzahlen(p, log, standard_echtzeit(log)))
            speichere_bericht(p, text)
            st.session_state["wb"] = text
        if "wb" in st.session_state:
            with st.container(border=True):
                st.markdown(st.session_state["wb"])
            if p.email_an and email_bereit() and st.button(f"Per E-Mail an {p.email_an} senden"):
                try:
                    sende_email(p.email_an, f"Wochenbericht {p.name}", st.session_state["wb"])
                    st.success("Gesendet.")
                except Exception as fehler:  # noqa: BLE001
                    st.error(str(fehler))
            elif not email_bereit():
                st.caption("E-Mail-Versand: SMTP_SERVER, SMTP_NUTZER, SMTP_PASSWORT als Umgebungsvariablen setzen (siehe ERKLAERUNG.md).")
    with b:
        st.subheader("Gespeicherte Berichte")
        dateien = sorted(p.berichte.glob("*.md"), reverse=True)
        if not dateien:
            st.caption("Noch keine.")
        else:
            wahl = st.selectbox("Bericht", dateien, format_func=lambda f: f.stem.replace("_", " "))
            st.download_button("Herunterladen", wahl.read_text(encoding="utf-8"), wahl.name)
            with st.expander("Anzeigen"):
                st.markdown(wahl.read_text(encoding="utf-8"))
    st.subheader("Automatisch jeden Montag")
    st.code(f'.venv/bin/python -m copilot zeitplan "{p.name}"', language="bash")
    st.caption("Erstellt eine macOS-Zeitplan-Datei und zeigt die zwei Befehle zum Aktivieren (siehe ERKLAERUNG.md, Teil 6).")


def seite_hilfe():
    st.title("❓ Hilfe")
    erkl = Path(__file__).resolve().parent.parent / "ERKLAERUNG.md"
    st.markdown(erkl.read_text(encoding="utf-8") if erkl.exists() else "ERKLAERUNG.md fehlt.")


