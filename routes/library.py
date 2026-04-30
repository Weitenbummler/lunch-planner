"""
routes/library.py – Gerichte-Bibliothek (Seite)

Stellt die Pflege-Seite für die Gerichte-Bibliothek bereit.
Die eigentlichen Daten-Operationen (CRUD) laufen über die REST-API.
Diese Route liefert nur das HTML-Grundgerüst mit den Kategoriedaten.
"""

from flask import Blueprint, render_template
from modules import dishes as dishes_mod

library_bp = Blueprint('library', __name__)


@library_bp.route('/')
def index():
    """Rendert die Bibliotheks-Seite mit allen verfügbaren Kategorien."""
    return render_template('library.html', categories=dishes_mod.CATEGORIES)
