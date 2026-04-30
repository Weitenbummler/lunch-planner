"""
routes/planner_routes.py – Wochenplaner (Seite)

Stellt den interaktiven Wochenplaner bereit.
Unterstützt Wochen- und Monatsansicht mit Drag & Drop
(Desktop) sowie Tap-to-Select (Tablet/Smartphone).
Die eigentlichen Plan-Operationen laufen über die REST-API.
"""

from flask import Blueprint, render_template
from modules import dishes as dishes_mod

planner_bp = Blueprint('planner', __name__)


@planner_bp.route('/')
@planner_bp.route('/<int:year>/<int:week>')
def index(year=None, week=None):
    """
    Rendert den Planer. Jahr und Woche können optional als URL-Segmente
    übergeben werden – das JavaScript übernimmt dann die Navigation.
    """
    from modules.config import get_config
    cfg             = get_config()
    include_weekend = cfg.get('planning', {}).get('include_weekend', False)
    return render_template(
        'planner.html',
        categories=dishes_mod.CATEGORIES,
        include_weekend=include_weekend,
    )
