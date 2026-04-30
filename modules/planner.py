"""
modules/planner.py – Wochenplan-Verwaltung

Speichert und liest Essenspläne dateibasiert.
Pro ISO-Woche gibt es eine JSON-Datei unter data/plans/YYYY-WXX.json.

Dateiformat:
{
  "year": 2026,
  "week": 18,
  "days": {
    "2026-04-28": {"dish_id": "uuid"},
    "2026-04-29": {"dish_id": "uuid"}
  }
}
"""

import json
import os
from datetime import date, timedelta
from calendar import monthrange
from modules.config import get_data_dir

# Verzeichnis für Wochenplan-Dateien
PLANS_PATH = os.path.join(get_data_dir(), 'plans')


# ── Datei-IO ──────────────────────────────────────────────────────────────────

def _plan_file(year, week):
    """Gibt den Dateipfad für eine bestimmte ISO-Woche zurück."""
    return os.path.join(PLANS_PATH, f'{year}-W{week:02d}.json')


def get_week_plan(year, week):
    """
    Liest den Wochenplan für eine ISO-Woche.
    Gibt ein leeres Plan-Dict zurück, wenn keine Datei existiert.
    """
    path = _plan_file(year, week)
    if not os.path.exists(path):
        return {'year': year, 'week': week, 'days': {}}
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_week_plan(plan):
    """Speichert einen Wochenplan in die zugehörige Datei."""
    os.makedirs(PLANS_PATH, exist_ok=True)
    path = _plan_file(plan['year'], plan['week'])
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)


# ── Plan bearbeiten ───────────────────────────────────────────────────────────

def assign_dish(year, week, date_str, dish_id):
    """
    Weist einem Tag ein Gericht zu.
    Überschreibt eine vorhandene Zuweisung ohne Rückfrage.
    """
    plan = get_week_plan(year, week)
    plan['days'][date_str] = {'dish_id': dish_id}
    save_week_plan(plan)
    return plan


def remove_dish(year, week, date_str):
    """Entfernt das Gericht eines Tages aus dem Plan."""
    plan = get_week_plan(year, week)
    plan['days'].pop(date_str, None)
    save_week_plan(plan)
    return plan


# ── Monatsabfrage ─────────────────────────────────────────────────────────────

def get_month_days(year, month):
    """
    Sammelt alle Tageszuweisungen eines Kalendermonats.
    Da ein Monat mehrere ISO-Wochen überspannt, werden alle
    betroffenen Wochendateien gelesen und zusammengeführt.
    Gibt ein Dict {date_str: {dish_id}} zurück.
    """
    first_day = date(year, month, 1)
    last_day  = date(year, month, monthrange(year, month)[1])

    # Alle betroffenen ISO-Wochen ermitteln
    weeks_needed = set()
    current = first_day
    while current <= last_day:
        iso = current.isocalendar()
        weeks_needed.add((iso[0], iso[1]))
        current += timedelta(days=7)

    # Wochenpläne zusammenführen
    combined = {}
    for w_year, w_week in weeks_needed:
        plan = get_week_plan(w_year, w_week)
        combined.update(plan.get('days', {}))

    return combined


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def get_week_dates(year, week, include_weekend=False):
    """
    Gibt eine Liste von date-Objekten für eine ISO-Woche zurück.
    ISO-Woche beginnt am Montag (Wochentag 1).
    Mit include_weekend=True werden alle 7 Tage zurückgegeben,
    andernfalls nur Mo–Fr (5 Tage).
    """
    # ISO-Woche berechnen: 4. Januar liegt immer in Woche 1
    jan4   = date(year, 1, 4)
    monday = jan4 - timedelta(days=jan4.isoweekday() - 1) + timedelta(weeks=week - 1)
    num_days = 7 if include_weekend else 5
    return [monday + timedelta(days=i) for i in range(num_days)]
