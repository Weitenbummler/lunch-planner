"""
routes/api.py – REST-API

Alle Endpunkte sind unter /api/ erreichbar.
Antworten sind immer JSON.

Gerichte:      GET/POST /api/dishes
               PUT/DELETE /api/dishes/<id>
               GET /api/dish-averages

Plan:          GET /api/plan/<year>/<week>
               PUT/DELETE /api/plan/<year>/<week>/<date>
               GET /api/plan/month/<year>/<month>

Feiertage:     GET /api/holidays/<year>
               POST /api/holidays/<year>/refresh

Bewertungen:   GET /api/rating/<date>
               POST /api/rating/<date>/<alias>
               GET /api/ratings/<year>/<week>
               GET /api/stats/<year>/<month>
               GET /api/dishes/<id>/rating-summary

Metadaten:     GET /api/categories
               GET /api/config
"""

from datetime import date

from flask import Blueprint, current_app, jsonify, request

from modules import dishes as dishes_mod
from modules import holidays as holidays_mod
from modules import planner as planner_mod
from modules.config import get_config

api_bp = Blueprint('api', __name__)


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def _mqtt_publish(year, week):
    """Veröffentlicht den aktuellen Wochenplan via MQTT (wenn aktiviert)."""
    client = current_app.config.get('MQTT_CLIENT')
    if not client:
        return
    plan       = planner_mod.get_week_plan(year, week)
    dishes_map = dishes_mod.get_map()
    client.publish_week(plan, dishes_map)
    client.publish_today(str(date.today()), plan, dishes_map)


def _is_past(date_str):
    """Gibt True zurück wenn das Datum in der Vergangenheit liegt."""
    try:
        return date.fromisoformat(date_str) < date.today()
    except ValueError:
        return True


# ── Gerichte-Bibliothek ───────────────────────────────────────────────────────

@api_bp.route('/dishes', methods=['GET'])
def get_dishes():
    """Gibt alle Gerichte als Liste zurück."""
    return jsonify(dishes_mod.get_all())


@api_bp.route('/dishes', methods=['POST'])
def create_dish():
    """Legt ein neues Gericht an. Pflichtfelder: name, category."""
    d = request.get_json(force=True)
    if not d.get('name') or not d.get('category'):
        return jsonify({'error': 'name und category sind Pflicht'}), 400
    dish = dishes_mod.create(d['name'], d['category'], d.get('description', ''))
    return jsonify(dish), 201


@api_bp.route('/dishes/<dish_id>', methods=['PUT'])
def update_dish(dish_id):
    """Aktualisiert Name, Kategorie und Beschreibung eines Gerichts."""
    d    = request.get_json(force=True)
    dish = dishes_mod.update(dish_id, d['name'], d['category'], d.get('description', ''))
    if dish:
        return jsonify(dish)
    return jsonify({'error': 'Nicht gefunden'}), 404


@api_bp.route('/dishes/<dish_id>', methods=['DELETE'])
def delete_dish(dish_id):
    """
    Löscht ein Gericht. Gibt HTTP 409 zurück wenn das Gericht
    bereits bewertet wurde – bewertete Gerichte sind geschützt.
    """
    from modules import ratings as ratings_mod
    if ratings_mod.dish_has_ratings(dish_id):
        return jsonify({'error': 'Gericht hat Bewertungen und kann nicht gelöscht werden.'}), 409
    dishes_mod.delete(dish_id)
    return jsonify({'ok': True})


@api_bp.route('/dish-averages', methods=['GET'])
def dish_averages():
    """Gibt den Bewertungsdurchschnitt für alle bewerteten Gerichte zurück."""
    from modules import ratings as ratings_mod
    return jsonify(ratings_mod.get_all_dish_averages())


# ── Wochenplan ────────────────────────────────────────────────────────────────

@api_bp.route('/plan/<int:year>/<int:week>', methods=['GET'])
def get_week_plan(year, week):
    """Gibt den Wochenplan einer ISO-Woche zurück."""
    return jsonify(planner_mod.get_week_plan(year, week))


@api_bp.route('/plan/<int:year>/<int:week>/<date_str>', methods=['PUT'])
def assign_dish(year, week, date_str):
    """
    Weist einem Tag ein Gericht zu.
    Vergangene Tage sind gesperrt (HTTP 403).
    Löst nach erfolgreichem Speichern einen MQTT-Publish aus.
    """
    if _is_past(date_str):
        return jsonify({'error': 'Vergangene Tage können nicht geändert werden'}), 403
    d    = request.get_json(force=True)
    plan = planner_mod.assign_dish(year, week, date_str, d['dish_id'])
    _mqtt_publish(year, week)
    return jsonify(plan)


@api_bp.route('/plan/<int:year>/<int:week>/<date_str>', methods=['DELETE'])
def remove_dish(year, week, date_str):
    """
    Entfernt das Gericht eines Tages aus dem Plan.
    Vergangene Tage sind gesperrt (HTTP 403).
    """
    if _is_past(date_str):
        return jsonify({'error': 'Vergangene Tage können nicht geändert werden'}), 403
    plan = planner_mod.remove_dish(year, week, date_str)
    _mqtt_publish(year, week)
    return jsonify(plan)


@api_bp.route('/plan/month/<int:year>/<int:month>', methods=['GET'])
def get_month_plan(year, month):
    """Gibt alle Tageszuweisungen eines Kalendermonats zurück."""
    return jsonify(planner_mod.get_month_days(year, month))


# ── Feiertage und Schulferien ─────────────────────────────────────────────────

@api_bp.route('/holidays/<int:year>', methods=['GET'])
def get_holidays(year):
    """
    Gibt Feiertage und Schulferien für das konfigurierte Bundesland zurück.
    Schulferien werden gecacht (data/cache/ferien_BB_YYYY.json).
    """
    cfg   = get_config()
    state = cfg.get('region', {}).get('bundesland', 'BB')
    data  = holidays_mod.get_special_days(state, year)
    return jsonify(data)


@api_bp.route('/holidays/<int:year>/refresh', methods=['POST'])
def refresh_holidays(year):
    """Erzwingt eine Neu-Abfrage der Schulferien-API und aktualisiert den Cache."""
    cfg   = get_config()
    state = cfg.get('region', {}).get('bundesland', 'BB')
    holidays_mod.refresh_cache(state, year)
    return jsonify({'ok': True})


# ── Bewertungen ───────────────────────────────────────────────────────────────

@api_bp.route('/rating/<date_str>', methods=['GET'])
def get_rating(date_str):
    """Gibt alle Bewertungen für einen Tag sowie Bewertbarkeit zurück."""
    from modules import ratings as ratings_mod
    r        = ratings_mod.get_rating(date_str)
    ok, reason = ratings_mod.is_rateable(date_str)
    return jsonify({
        'ratings':  r,
        'dish_id':  ratings_mod.get_rating_dish_id(date_str),
        'rateable': ok,
        'reason':   reason,
        'smileys':  ratings_mod.get_smileys(),
        'raters':   ratings_mod.get_raters(),
    })


@api_bp.route('/rating/<date_str>/<alias>', methods=['POST'])
def set_rating(date_str, alias):
    """
    Speichert die Bewertung einer Person für einen Tag.
    Pflichtfelder: rating (1–5), dish_id (UUID des Gerichts).
    Die dish_id stellt die Verknüpfung Bewertung↔Gericht her.
    """
    from modules import ratings as ratings_mod
    d = request.get_json(force=True)
    try:
        value   = int(d.get('rating', 0))
        dish_id = d.get('dish_id', '')
        if not dish_id:
            return jsonify({'error': 'dish_id fehlt'}), 400
        result = ratings_mod.set_rating(date_str, alias, value, dish_id)
        return jsonify(result)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400


@api_bp.route('/ratings/<int:year>/<int:week>', methods=['GET'])
def get_week_ratings(year, week):
    """Gibt alle Bewertungen einer ISO-Woche zurück."""
    from modules import ratings as ratings_mod
    return jsonify(ratings_mod.get_week_ratings(year, week))


@api_bp.route('/stats/<int:year>/<int:month>', methods=['GET'])
def get_stats(year, month):
    """Gibt die Bewertungsstatistik für einen Kalendermonat zurück."""
    from modules import ratings as ratings_mod
    return jsonify(ratings_mod.get_month_stats(year, month))


@api_bp.route('/dishes/<dish_id>/rating-summary', methods=['GET'])
def dish_rating_summary(dish_id):
    """Gibt die aggregierte Bewertungsübersicht für ein einzelnes Gericht zurück."""
    from modules import ratings as ratings_mod
    return jsonify(ratings_mod.get_dish_rating_summary(dish_id))


# ── Metadaten ─────────────────────────────────────────────────────────────────

@api_bp.route('/categories', methods=['GET'])
def get_categories():
    """Gibt alle Gerichte-Kategorien mit Icon, Label und Farben zurück."""
    return jsonify(dishes_mod.CATEGORIES)


@api_bp.route('/config', methods=['GET'])
def get_app_config():
    """Gibt die öffentlichen App-Einstellungen zurück (kein Secret Key)."""
    cfg = get_config()
    return jsonify({
        'bundesland':      cfg.get('region', {}).get('bundesland', 'BB'),
        'include_weekend': cfg.get('planning', {}).get('include_weekend', False),
        'mqtt_enabled':    cfg.get('mqtt', {}).get('enabled', False),
    })
