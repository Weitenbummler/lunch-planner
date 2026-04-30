"""
routes/stats.py – Bewertungsstatistik (Seite)

Zeigt die monatliche Bewertungsauswertung je Person sowie
eine gerichts-übergreifende Top-10-Liste.
Die Daten werden client-seitig per API geladen (/api/stats/).
Jahr und Monat können als URL-Segmente übergeben werden.
"""

from datetime import date
from flask import Blueprint, render_template
from modules import dishes as dishes_mod

stats_bp = Blueprint('stats', __name__)


@stats_bp.route('/')
@stats_bp.route('/<int:year>/<int:month>')
def index(year=None, month=None):
    """
    Rendert die Statistik-Seite.
    Ohne Parameter wird der aktuelle Monat verwendet.
    """
    if year is None or month is None:
        today = date.today()
        year, month = today.year, today.month
    return render_template(
        'stats.html',
        categories=dishes_mod.CATEGORIES,
        year=year,
        month=month,
    )
