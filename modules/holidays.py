"""
modules/holidays.py – Feiertage und Schulferien

Kombiniert zwei Datenquellen:
1. Python-Bibliothek 'holidays' → gesetzliche Feiertage je Bundesland
2. Ferien-API (ferien-api.maxleistner.de) → Schulferienzeiten

Die Schulferien werden in data/cache/ferien_{state}_{year}.json
gecacht, um wiederholte API-Aufrufe zu vermeiden.

API-Format: GET https://ferien-api.maxleistner.de/api/v1/{year}/{STATE}
Bundesland-Kürzel (Großbuchstaben): BB, BE, BW, BY, HB, HE, HH, MV,
                                     NI, NW, RP, SH, SL, SN, ST, TH
"""

import json
import os
import logging
from datetime import date, timedelta

import holidays as holidays_lib
import requests

from modules.config import get_data_dir

# Verzeichnis für den Schulferien-Cache
CACHE_PATH = os.path.join(get_data_dir(), 'cache')

# Korrekte URL laut API-Dokumentation: Jahr zuerst, dann Bundesland-Kürzel
FERIEN_API = 'https://ferien-api.maxleistner.de/api/v1/{year}/{state}'

logger = logging.getLogger(__name__)

# Übersetzungstabelle: englische → deutsche Feiertagsnamen
# Wird als Fallback verwendet, wenn die holidays-Bibliothek englische Namen liefert
_EN_TO_DE = {
    "New Year's Day":               "Neujahr",
    "Good Friday":                  "Karfreitag",
    "Easter Sunday":                "Ostersonntag",
    "Easter Monday":                "Ostermontag",
    "Labour Day":                   "Tag der Arbeit",
    "Labor Day":                    "Tag der Arbeit",
    "Ascension Day":                "Christi Himmelfahrt",
    "Whit Sunday":                  "Pfingstsonntag",
    "Whit Monday":                  "Pfingstmontag",
    "Corpus Christi":               "Fronleichnam",
    "Assumption of Mary":           "Mariä Himmelfahrt",
    "German Unity Day":             "Tag der Deutschen Einheit",
    "Reformation Day":              "Reformationstag",
    "All Saints' Day":              "Allerheiligen",
    "Christmas Day":                "1. Weihnachtstag",
    "Second Day of Christmas":      "2. Weihnachtstag",
    "Christmas":                    "1. Weihnachtstag",
    "International Women's Day":    "Internationaler Frauentag",
    "World Children's Day":         "Weltkindertag",
    "Repentance and Prayer Day":    "Buß- und Bettag",
    "Day of Prayer and Repentance": "Buß- und Bettag",
}


def _de_name(name):
    """Übersetzt einen englischen Feiertagsnamen ins Deutsche (Fallback)."""
    return _EN_TO_DE.get(name, name)


# ── Gesetzliche Feiertage ─────────────────────────────────────────────────────

def get_public_holidays(year, state):
    """
    Gibt {date_str: name} für alle gesetzlichen Feiertage
    des angegebenen Bundeslandes und Jahres zurück.
    Versucht zuerst language='de' (neuere Library-Versionen),
    fällt bei TypeError auf die ältere API zurück und übersetzt dann manuell.
    """
    try:
        try:
            # Neuere Versionen der holidays-Library unterstützen language='de'
            de = holidays_lib.Germany(state=state, years=year, language='de')
        except TypeError:
            # Ältere Versionen kennen den language-Parameter nicht
            de = holidays_lib.Germany(state=state, years=year)
        return {str(d): _de_name(name) for d, name in de.items()}
    except Exception as e:
        logger.warning(f"Feiertage konnten nicht geladen werden: {e}")
        return {}


# ── Schulferien ───────────────────────────────────────────────────────────────

def _cache_file(state, year):
    """Gibt den Pfad zur Cache-Datei für ein Bundesland/Jahr zurück."""
    return os.path.join(CACHE_PATH, f'ferien_{state}_{year}.json')


def get_school_vacations_raw(state, year):
    """
    Lädt die Rohdaten der Schulferien von der API oder aus dem Cache.
    Beim ersten Aufruf wird die API abgefragt und das Ergebnis gecacht.
    Schlägt die API fehl, wird eine leere Liste zurückgegeben.
    """
    os.makedirs(CACHE_PATH, exist_ok=True)
    cache = _cache_file(state, year)

    # Cache-Treffer: gespeicherte Daten direkt verwenden
    if os.path.exists(cache):
        with open(cache, 'r', encoding='utf-8') as f:
            return json.load(f)

    # API-Abfrage: Bundesland-Kürzel muss in Großbuchstaben übergeben werden
    try:
        url  = FERIEN_API.format(year=year, state=state.upper())
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        with open(cache, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return data
    except Exception as e:
        logger.warning(f"Schulferien API nicht erreichbar ({state}/{year}): {e}")
        return []


def get_vacation_days(state, year):
    """
    Wandelt die Rohdaten der Schulferien in ein Tages-Dict um.
    Gibt {date_str: ferienname} für jeden einzelnen Ferientag zurück.
    """
    raw    = get_school_vacations_raw(state, year)
    result = {}
    for v in raw:
        try:
            name  = v.get('name', 'Schulferien')
            start = date.fromisoformat(v['start'][:10])
            end   = date.fromisoformat(v['end'][:10])
            # Jeden einzelnen Tag des Ferienzeitraums eintragen
            cur = start
            while cur <= end:
                result[str(cur)] = name
                cur += timedelta(days=1)
        except Exception:
            pass  # Fehlerhafte Einträge überspringen
    return result


def refresh_cache(state, year):
    """
    Erzwingt eine Neu-Abfrage der Schulferien-API für ein Bundesland/Jahr.
    Löscht den vorhandenen Cache und lädt die Daten neu.
    """
    cache = _cache_file(state, year)
    if os.path.exists(cache):
        os.remove(cache)
    return get_school_vacations_raw(state, year)


# ── Kombinierte Abfrage ───────────────────────────────────────────────────────

def get_special_days(state, year):
    """
    Gibt ein Dict mit allen Feiertagen und Schulferientagen zurück.
    Struktur: {'holidays': {date_str: name}, 'vacations': {date_str: name}}
    """
    return {
        'holidays':  get_public_holidays(year, state),
        'vacations': get_vacation_days(state, year),
    }
