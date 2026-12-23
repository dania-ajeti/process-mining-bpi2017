"""Anbindung an Unternehmensdatenbanken (PostgreSQL, MySQL, SQL Server, SQLite …)."""
from __future__ import annotations

import re

import pandas as pd
from sqlalchemy import create_engine, text


def verbindung(url: str):
    """Erstellt eine Datenbankverbindung aus einer SQLAlchemy-URL.

    Beispiele:
      sqlite:///data/bank_simulation.db
      postgresql+psycopg2://lesenutzer:passwort@server:5432/firma
      mysql+pymysql://lesenutzer:passwort@server:3306/firma
    """
    return create_engine(url, pool_pre_ping=True)


def teste_verbindung(url: str) -> tuple[bool, str]:
    try:
        with verbindung(url).connect() as v:
            v.execute(text("SELECT 1"))
        return True, "Verbindung erfolgreich."
    except Exception as fehler:  # noqa: BLE001 – Fehlermeldung soll im Tool sichtbar sein
        return False, f"Keine Verbindung: {fehler}"


def lade_aus_datenbank(url: str, sql: str) -> pd.DataFrame:
    """Führt eine Lese-Abfrage aus und gibt das Ergebnis als Tabelle zurück.

    Aus Sicherheitsgründen sind nur SELECT-Abfragen (bzw. WITH … SELECT) erlaubt.
    """
    ohne_kommentare = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S).strip()  # kommentare zählen nicht
    erster = ohne_kommentare.split(None, 1)[0].lower() if ohne_kommentare else ""
    if erster not in ("select", "with"):
        raise ValueError("Nur Lese-Abfragen (SELECT) sind erlaubt.")
    with verbindung(url).connect() as v:
        return pd.read_sql_query(text(sql), v)


def tabellen(url: str) -> list[str]:
    from sqlalchemy import inspect
    return inspect(verbindung(url)).get_table_names()
