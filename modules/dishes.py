"""
modules/dishes.py – Gerichte-Bibliothek (CRUD)

Verwaltet die Liste aller Gerichte in data/dishes.json.
Jedes Gericht hat eine UUID als eindeutigen Schlüssel, einen
Namen, eine Kategorie und eine optionale Beschreibung.

Kategorien sind fest kodiert und enthalten Icon (Emoji),
Anzeigename sowie Farb- und Hintergrundwerte für die UI.
"""

import json
import uuid
import os
from modules.config import get_data_dir

# Pfad zur Gerichte-Datei
DATA_PATH = os.path.join(get_data_dir(), 'dishes.json')

# Verfügbare Kategorien mit Darstellungsmetadaten
CATEGORIES = {
    'hauptgericht': {'label': 'Hauptgericht', 'icon': '🍽️', 'color': '#e67e22', 'bg': '#fdf0e0'},
    'pasta':        {'label': 'Pasta',         'icon': '🍝', 'color': '#c0392b', 'bg': '#fce8e8'},
    'suppe':        {'label': 'Suppe',          'icon': '🍲', 'color': '#f39c12', 'bg': '#fef9e0'},
    'salat':        {'label': 'Salat',          'icon': '🥗', 'color': '#27ae60', 'bg': '#e8f8ee'},
    'vegetarisch':  {'label': 'Vegetarisch',    'icon': '🥦', 'color': '#2ecc71', 'bg': '#e4f9ec'},
    'fisch':        {'label': 'Fisch',          'icon': '🐟', 'color': '#2980b9', 'bg': '#e3f0fb'},
    'suessspeise':  {'label': 'Süßspeise',      'icon': '🍰', 'color': '#8e44ad', 'bg': '#f3e8fb'},
    'asiatisch':    {'label': 'Asiatisch',      'icon': '🍜', 'color': '#16a085', 'bg': '#e0f5f1'},
    'grill':        {'label': 'Grill',          'icon': '🥩', 'color': '#c0392b', 'bg': '#fce8e8'},
    'sandwich':     {'label': 'Sandwich',       'icon': '🥪', 'color': '#795548', 'bg': '#efebe9'},
    'sonstiges':    {'label': 'Sonstiges',      'icon': '🍴', 'color': '#607d8b', 'bg': '#eceff1'},
}


# ── Datei-IO ──────────────────────────────────────────────────────────────────

def _load():
    """Liest dishes.json und gibt die Liste zurück (leer bei fehlender Datei)."""
    if not os.path.exists(DATA_PATH):
        return []
    with open(DATA_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def _save(dishes):
    """Schreibt die Gerichte-Liste in dishes.json."""
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, 'w', encoding='utf-8') as f:
        json.dump(dishes, f, ensure_ascii=False, indent=2)


# ── Öffentliche API ───────────────────────────────────────────────────────────

def get_all():
    """Gibt alle Gerichte als Liste zurück."""
    return _load()


def get_by_id(dish_id):
    """Gibt ein einzelnes Gericht anhand seiner UUID zurück, oder None."""
    return next((d for d in _load() if d['id'] == dish_id), None)


def get_map():
    """Gibt ein Dict {id: gericht} zurück – nützlich für schnelle Lookups."""
    return {d['id']: d for d in _load()}


def create(name, category, description=''):
    """Legt ein neues Gericht an und gibt es zurück."""
    dishes = _load()
    dish = {
        'id':          str(uuid.uuid4()),   # eindeutiger Schlüssel, unveränderlich
        'name':        name.strip(),
        'category':    category,
        'description': description.strip(),
    }
    dishes.append(dish)
    _save(dishes)
    return dish


def update(dish_id, name, category, description=''):
    """Aktualisiert Name, Kategorie und Beschreibung eines Gerichts."""
    dishes = _load()
    for d in dishes:
        if d['id'] == dish_id:
            d['name']        = name.strip()
            d['category']    = category
            d['description'] = description.strip()
            _save(dishes)
            return d
    return None  # Gericht nicht gefunden


def delete(dish_id):
    """
    Löscht ein Gericht aus der Bibliothek.
    Hinweis: Der API-Endpunkt prüft vorher, ob Bewertungen vorliegen.
    Bewertete Gerichte dürfen nicht gelöscht werden (HTTP 409).
    """
    dishes = [d for d in _load() if d['id'] != dish_id]
    _save(dishes)
    return True
