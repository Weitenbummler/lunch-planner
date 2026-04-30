"""
modules/ratings.py – Bewertungssystem

Bewertungen gelten dem GERICHT, nicht dem Tag.
Dadurch können Gerichts-Statistiken über mehrere Auftritte
(an verschiedenen Tagen) aggregiert werden.

Dateiformat: data/ratings/YYYY-MM-DD.json
{
  "dish_id": "uuid",          ← Pflicht: Verknüpfung mit dem Gericht
  "ratings": {
    "Ma": {"rating": 4, "updated": "2026-04-28T15:05:00"},
    "Pa": {"rating": 5, "updated": "2026-04-28T16:00:00"}
  }
}

Bewertungs-Zeitfenster:
  - Frühestens ab 15:00 Uhr am Serviertag
  - Änderbar bis zu 3 Tage danach
  - Danach gesperrt (Bewertungszeitraum abgelaufen)

Skalierung: 1 (Schlecht) bis 5 (Sehr gut)
"""

import json
import os
from datetime import date, datetime, timedelta
from calendar import monthrange

from modules.config import get_data_dir, get_config

# Verzeichnis für Bewertungsdateien (eine JSON-Datei pro Tag)
RATINGS_PATH      = os.path.join(get_data_dir(), 'ratings')

# Konfigurierbare Zeitgrenzen
RATING_HOUR_FROM     = 15   # Ab dieser Uhrzeit darf bewertet werden
RATING_EDITABLE_DAYS = 3    # Bis zu N Tage nach dem Serviertag änderbar

# Bewertungsskala: Int-Key → Anzeige-Dict
SMILEYS = {
    1: {'emoji': '😢', 'label': 'Schlecht'},
    2: {'emoji': '😕', 'label': 'Nicht so gut'},
    3: {'emoji': '😐', 'label': 'Ok'},
    4: {'emoji': '🙂', 'label': 'Gut'},
    5: {'emoji': '😄', 'label': 'Sehr gut'},
}


# ── Rater-Konfiguration ───────────────────────────────────────────────────────

def get_raters():
    """
    Liest die konfigurierten Bewerter aus config.yaml.
    Kürzt den Alias auf maximal 2 Zeichen.
    Gibt eine Liste von {'name': ..., 'alias': ...} zurück.
    """
    cfg    = get_config()
    result = []
    for r in cfg.get('raters', []):
        name  = str(r.get('name', '?')).strip()
        alias = str(r.get('alias', name[:2])).strip()[:2]
        result.append({'name': name, 'alias': alias})
    return result


# ── Datei-IO ──────────────────────────────────────────────────────────────────

def _rating_file(date_str):
    """Gibt den Pfad zur Bewertungsdatei für einen bestimmten Tag zurück."""
    return os.path.join(RATINGS_PATH, f'{date_str}.json')


def _load(date_str):
    """
    Liest die Bewertungsdatei eines Tages.
    Migriert automatisch das alte Format (einzelne Bewertung ohne dish_id)
    in das neue Multi-Personen-Format.
    Gibt ein leeres Dict zurück wenn keine Datei existiert.
    """
    path = _rating_file(date_str)
    if not os.path.exists(path):
        return {}
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Migration: Altes Format hatte direkt {rating: N, updated: ...}
    if 'rating' in data and 'ratings' not in data:
        data = {'dish_id': None, 'ratings': {'__legacy__': {
            'rating':  data['rating'],
            'updated': data.get('updated', ''),
        }}}
        _write(date_str, data)  # Migrierte Datei sofort zurückschreiben

    return data


def _write(date_str, data):
    """Schreibt die Bewertungsdaten für einen Tag in die JSON-Datei."""
    os.makedirs(RATINGS_PATH, exist_ok=True)
    with open(_rating_file(date_str), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── Zeitfenster-Prüfung ───────────────────────────────────────────────────────

def is_rateable(date_str):
    """
    Prüft ob ein Tag aktuell bewertet oder geändert werden darf.
    Gibt (True, 'ok') oder (False, Grundtext) zurück.
    """
    try:
        day = date.fromisoformat(date_str)
    except ValueError:
        return False, 'Ungültiges Datum'

    today = date.today()
    now   = datetime.now()

    if day > today:
        return False, 'Zukünftiger Tag'

    # Am Serviertag selbst: erst ab RATING_HOUR_FROM Uhr
    if day == today and now.hour < RATING_HOUR_FROM:
        return False, f'Bewertung erst ab {RATING_HOUR_FROM}:00 Uhr möglich'

    # Zu weit in der Vergangenheit: Änderungszeitraum abgelaufen
    if (today - day).days > RATING_EDITABLE_DAYS:
        return False, f'Bewertungszeitraum ({RATING_EDITABLE_DAYS} Tage) abgelaufen'

    return True, 'ok'


# ── Lesen ─────────────────────────────────────────────────────────────────────

def get_rating(date_str):
    """
    Gibt alle Personen-Bewertungen für einen Tag zurück.
    Format: {alias: {'rating': N, 'updated': '...'}}
    """
    return _load(date_str).get('ratings', {})


def get_rating_dish_id(date_str):
    """Gibt die dish_id zurück, die für diesen Tag bewertet wurde."""
    return _load(date_str).get('dish_id')


def get_week_ratings(year, week):
    """
    Gibt alle Bewertungen einer ISO-Woche zurück.
    Format: {date_str: {alias: {rating, updated}}}
    """
    from modules.planner import get_week_dates
    cfg             = get_config()
    include_weekend = cfg.get('planning', {}).get('include_weekend', False)
    result = {}
    for d in get_week_dates(year, week, include_weekend):
        ds = str(d)
        r  = get_rating(ds)
        if r:
            result[ds] = r
    return result


# ── Schreiben ─────────────────────────────────────────────────────────────────

def set_rating(date_str, alias, value, dish_id):
    """
    Speichert die Bewertung einer Person für einen Tag.
    Verknüpft die Bewertung zwingend mit der dish_id des Gerichts,
    damit die Statistik gerichts-bezogen auswertbar bleibt.
    Wirft ValueError wenn das Datum nicht bewertbar ist oder
    der Alias nicht konfiguriert wurde.
    """
    ok, reason = is_rateable(date_str)
    if not ok:
        raise ValueError(reason)
    if value not in SMILEYS:
        raise ValueError(f'Ungültige Bewertung: {value} (erlaubt: 1–5)')

    # Alias gegen die konfigurierten Bewerter prüfen
    aliases = [r['alias'] for r in get_raters()]
    if alias not in aliases:
        raise ValueError(f'Unbekannter Alias: {alias}')

    data    = _load(date_str)
    ratings = data.get('ratings', {})
    ratings[alias] = {
        'rating':  value,
        'updated': datetime.now().isoformat(timespec='seconds'),
    }
    # dish_id bleibt erhalten falls bereits gesetzt (erste Bewertung setzt sie)
    _write(date_str, {'dish_id': dish_id or data.get('dish_id'), 'ratings': ratings})
    return ratings


# ── Gerichts-bezogene Auswertung ──────────────────────────────────────────────

def _all_rating_files():
    """
    Liest alle Bewertungsdateien und gibt sie als Dict zurück.
    Format: {date_str: daten-dict}
    Wird von mehreren Statistikfunktionen genutzt.
    """
    if not os.path.exists(RATINGS_PATH):
        return {}
    result = {}
    for fn in os.listdir(RATINGS_PATH):
        if fn.endswith('.json'):
            ds = fn[:-5]  # Dateiname ohne .json = date_str
            result[ds] = _load(ds)
    return result


def dish_has_ratings(dish_id):
    """
    Prüft ob ein Gericht mindestens eine Bewertung hat.
    Wird vom Lösch-Endpunkt verwendet: bewertete Gerichte
    dürfen nicht aus der Bibliothek entfernt werden.
    """
    for ds, data in _all_rating_files().items():
        if data.get('dish_id') == dish_id and data.get('ratings'):
            return True
    return False


def get_dish_rating_summary(dish_id):
    """
    Aggregiert alle Bewertungen eines Gerichts über alle Tage.
    Das gleiche Gericht kann an mehreren Tagen serviert worden sein –
    alle Bewertungen fließen zusammen.
    Gibt {'overall': {counts, total, avg}, 'per_alias': {...}} zurück.
    """
    raters    = get_raters()
    aliases   = [r['alias'] for r in raters]
    per_alias = {a: {v: 0 for v in SMILEYS} for a in aliases}
    overall_counts = {v: 0 for v in SMILEYS}

    for ds, data in _all_rating_files().items():
        if data.get('dish_id') != dish_id:
            continue
        for alias, entry in data.get('ratings', {}).items():
            val = entry.get('rating')
            if val not in SMILEYS:
                continue
            overall_counts[val] += 1
            if alias in per_alias:
                per_alias[alias][val] += 1

    total = sum(overall_counts.values())
    avg   = round(sum(v * n for v, n in overall_counts.items()) / total, 1) if total else None
    return {
        'overall':   {'counts': overall_counts, 'total': total, 'avg': avg},
        'per_alias': per_alias,
    }


def get_all_dish_averages():
    """
    Berechnet den Bewertungsdurchschnitt für alle je bewerteten Gerichte.
    Gibt {dish_id: {'avg': float, 'total': int}} zurück.
    Wird in der Bibliothek und für die Top-10-Liste verwendet.
    """
    totals = {}  # dish_id → {sum, count}

    for ds, data in _all_rating_files().items():
        dish_id = data.get('dish_id')
        if not dish_id:
            continue
        for entry in data.get('ratings', {}).values():
            val = entry.get('rating')
            if val not in SMILEYS:
                continue
            if dish_id not in totals:
                totals[dish_id] = {'sum': 0, 'count': 0}
            totals[dish_id]['sum']   += val
            totals[dish_id]['count'] += 1

    return {
        did: {
            'avg':   round(v['sum'] / v['count'], 1),
            'total': v['count'],
        }
        for did, v in totals.items() if v['count'] > 0
    }


def get_dish_cook_counts():
    """
    Zählt wie oft jedes Gericht bisher im Wochenplan eingeplant war.
    Durchsucht alle Plan-Dateien in data/plans/.
    Gibt {dish_id: anzahl} zurück.
    """
    import glob
    plans_path = os.path.join(get_data_dir(), 'plans')
    counts = {}
    for path in glob.glob(os.path.join(plans_path, '*.json')):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                plan = json.load(f)
            for day_data in plan.get('days', {}).values():
                dish_id = day_data.get('dish_id')
                if dish_id:
                    counts[dish_id] = counts.get(dish_id, 0) + 1
        except Exception:
            pass
    return counts


# ── Monatsstatistik ───────────────────────────────────────────────────────────

def get_month_stats(year, month):
    """
    Erstellt die Bewertungsstatistik für einen Kalendermonat.
    Berücksichtigt nur vergangene Tage mit geplantem Gericht.
    Wochenenden werden nur einbezogen wenn include_weekend: true.

    Rückgabestruktur:
    {
      'year', 'month', 'raters', 'total_days',
      'stats': {
        alias: {counts, total_rated, total_days, not_rated, avg}
      },
      'top10': [{dish, avg, total}, ...]   ← Top-10 über alle Zeiten
    }
    """
    from modules.planner import get_month_days
    from modules import dishes as dishes_mod

    raters          = get_raters()
    aliases         = [r['alias'] for r in raters]
    cfg             = get_config()
    include_weekend = cfg.get('planning', {}).get('include_weekend', False)
    today           = date.today()

    # Alle beplanten, vergangenen Werktage des Monats sammeln
    plan_days = get_month_days(year, month)
    counted   = []   # Liste von (date_str, dish_id)
    for ds, day_data in plan_days.items():
        if not day_data.get('dish_id'):
            continue
        d = date.fromisoformat(ds)
        if d > today:
            continue  # Zukünftige Tage ausschließen
        if not include_weekend and d.weekday() >= 5:
            continue  # Wochenende ausschließen (konfigurierbar)
        counted.append((ds, day_data['dish_id']))

    # Personen-Statistik aufbauen
    stats = {}
    for alias in aliases:
        counts = {v: 0 for v in SMILEYS}
        for ds, dish_id in counted:
            r     = get_rating(ds)
            entry = r.get(alias)
            if entry and entry.get('rating') in SMILEYS:
                counts[entry['rating']] += 1
        total_rated = sum(counts.values())
        total_days  = len(counted)
        avg = round(sum(v * n for v, n in counts.items()) / total_rated, 1) if total_rated else None
        stats[alias] = {
            'counts':      counts,
            'total_rated': total_rated,
            'total_days':  total_days,
            'not_rated':   total_days - total_rated,
            'avg':         avg,
        }

    # Top-10 Gerichte: gilt über alle Zeiten (nicht nur den gewählten Monat)
    dish_avgs   = get_all_dish_averages()
    cook_counts = get_dish_cook_counts()   # Wie oft wurde das Gericht bereits gekocht?
    dishes_map  = dishes_mod.get_map()
    top10 = []
    # Sortierung: primär nach Durchschnitt (absteigend), sekundär nach Bewertungsanzahl
    for dish_id, av in sorted(dish_avgs.items(), key=lambda x: (-x[1]['avg'], -x[1]['total'])):
        dish = dishes_map.get(dish_id)
        if dish:
            top10.append({
                'dish':       dish,
                'avg':        av['avg'],
                'total':      av['total'],               # Anzahl Bewertungen
                'cook_count': cook_counts.get(dish_id, 0),  # Wie oft gekocht
            })
        if len(top10) >= 10:
            break

    return {
        'year':       year,
        'month':      month,
        'raters':     raters,
        'stats':      stats,
        'total_days': len(counted),
        'top10':      top10,
    }


def get_smileys():
    """Gibt die Bewertungsskala als Dict zurück (für Templates und API)."""
    return SMILEYS
