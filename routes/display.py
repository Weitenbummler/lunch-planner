"""
routes/display.py – Anzeigeseite (Wochenübersicht)

Stellt die Hauptansicht der App bereit. Die Seite ist für
die Darstellung auf einem Wandtablet optimiert und aktualisiert
sich alle 5 Minuten automatisch.

URL-Parameter (alle optional):
  year=2026      – ISO-Jahr für die Wochennavigation
  week=18        – ISO-Woche für die Wochennavigation
  theme=dark     – Erzwingt Dark/Light/Auto-Theme (überschreibt config.yaml)
  bg=transparent – Transparenter Hintergrund für HA-Dashboard-Karten
  title=0        – Blendet Titel und Datumszeile aus
  nav=0          – Blendet die Navigationsleiste aus

Beispiel-URL für HA-Webpage-Card (Kiosk-Modus):
  http://192.168.10.25:5050/?theme=dark&bg=transparent&title=0&nav=0
"""

from datetime import date, timedelta
from flask import Blueprint, render_template, request
from modules import dishes as dishes_mod
from modules import holidays as holidays_mod
from modules import planner as planner_mod
from modules import ratings as ratings_mod
from modules.config import get_config

display_bp = Blueprint('display', __name__)


def _clamp_week(year, week):
    """
    Begrenzt Jahr und Woche auf gültige Werte.
    Verhindert Navigation mehr als 2 Jahre in die Zukunft
    sowie vor das Jahr 2020.
    """
    today = date.today()
    if year > today.year + 2: year, week = today.year + 2, 52
    if year < 2020:           year, week = 2020, 1
    # Manche Jahre haben 53 ISO-Wochen (wenn der 28. Dezember in Woche 53 liegt)
    max_week = 52 if date(year, 12, 28).isocalendar()[1] != 53 else 53
    return year, max(1, min(week, max_week))


@display_bp.route('/')
def index():
    """
    Hauptroute der Anzeigeseite.
    Liest Wochenplan, Feiertage/Ferien und Bewertungen
    und übergibt alle Daten ans Template.
    """
    cfg   = get_config()
    today = date.today()
    iso   = today.isocalendar()

    # ── Wochennavigation aus URL-Parametern ──────────────────────────────
    try:
        year = int(request.args.get('year', iso[0]))
        week = int(request.args.get('week', iso[1]))
    except (ValueError, TypeError):
        year, week = iso[0], iso[1]
    year, week      = _clamp_week(year, week)
    is_current_week = (year == iso[0] and week == iso[1])

    # ── Theme-Auswahl (Priorität: URL > config.yaml > auto) ─────────────
    cfg_theme = cfg.get('display', {}).get('theme', 'auto')
    url_theme = request.args.get('theme', '').lower()
    theme     = url_theme if url_theme in ('dark', 'light', 'auto') else cfg_theme

    # Transparenter Hintergrund für HA-Dashboard-Karten
    transparent = request.args.get('bg', '').lower() == 'transparent'

    # ── Anzeige-Flags (URL überschreibt config.yaml) ─────────────────────
    disp_cfg = cfg.get('display', {})
    def _bool_param(param, key, default=True):
        """Liest einen Bool-Parameter aus URL oder config.yaml."""
        v = request.args.get(param, '').lower()
        if v in ('0', 'false', 'no', 'off'): return False
        if v in ('1', 'true', 'yes', 'on'):  return True
        return disp_cfg.get(key, default)

    show_title = _bool_param('title', 'show_title', True)
    show_nav   = _bool_param('nav',   'show_nav',   True)

    # ── Daten laden ───────────────────────────────────────────────────────
    include_weekend = cfg.get('planning', {}).get('include_weekend', False)
    state           = cfg.get('region',   {}).get('bundesland', 'BB')

    plan         = planner_mod.get_week_plan(year, week)
    dishes_map   = dishes_mod.get_map()
    special      = holidays_mod.get_special_days(state, year)
    week_ratings = ratings_mod.get_week_ratings(year, week)
    raters       = ratings_mod.get_raters()

    # Tages-Liste mit allen nötigen Infos für das Template aufbauen
    week_dates = planner_mod.get_week_dates(year, week, include_weekend)
    days = []
    for d in week_dates:
        ds          = str(d)
        day_data    = plan['days'].get(ds, {})
        dish        = dishes_map.get(day_data.get('dish_id', '')) if day_data else None
        day_ratings = week_ratings.get(ds, {})
        rateable, _ = ratings_mod.is_rateable(ds)
        days.append({
            'date':     d,
            'date_str': ds,
            'is_today': d == today,
            'is_past':  d < today,
            'dish':     dish,
            'holiday':  special['holidays'].get(ds),   # Name des Feiertags oder None
            'vacation': special['vacations'].get(ds),  # Name der Schulferien oder None
            'ratings':  day_ratings,    # {alias: {rating, updated}}
            'rateable': rateable,       # False → Bewertungs-UI gesperrt
        })

    # ── Navigations-URLs berechnen ────────────────────────────────────────
    monday   = week_dates[0]
    prev_iso = (monday - timedelta(days=7)).isocalendar()
    next_iso = (monday + timedelta(days=7)).isocalendar()

    def nav_url(y, w):
        """Baut die Navigations-URL und erhält aktive URL-Parameter."""
        p = [f'year={y}', f'week={w}']
        if url_theme:      p.append(f'theme={url_theme}')
        if transparent:    p.append('bg=transparent')
        if not show_title: p.append('title=0')
        if not show_nav:   p.append('nav=0')
        return '/?' + '&'.join(p)

    return render_template(
        'display.html',
        days=days,
        today=today,
        year=year,
        week=week,
        monday=week_dates[0],
        sunday=week_dates[-1],
        is_current_week=is_current_week,
        prev_url=nav_url(prev_iso[0], prev_iso[1]),
        next_url=nav_url(next_iso[0], next_iso[1]),
        today_url=nav_url(iso[0], iso[1]),
        categories=dishes_mod.CATEGORIES,
        smileys=ratings_mod.get_smileys(),
        raters=raters,
        show_title=show_title,
        show_nav=show_nav,
        theme=theme,
        transparent=transparent,
    )
