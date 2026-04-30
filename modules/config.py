"""
modules/config.py – Konfigurationslader und Pfadverwaltung

Trennt Code, Konfiguration und Daten sauber voneinander:

  Code:          /opt/lunch-planner/          (bei Updates überschreiben)
  Konfiguration: /etc/lunch-planner/config.yaml  (niemals überschreiben)
  Daten:         /var/lib/lunch-planner/          (niemals überschreiben)

Für lokale Entwicklung ohne installierte Pfade werden automatisch
Fallback-Pfade relativ zum Projektverzeichnis verwendet.

Pfade können über Umgebungsvariablen überschrieben werden:
  LUNCH_PLANNER_CONFIG  – Pfad zur config.yaml
  LUNCH_PLANNER_DATA    – Pfad zum Datenverzeichnis
"""

import os
import yaml

# Absolutes Wurzelverzeichnis des Codes (dieses Modul liegt in modules/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Suchpfade für die Konfigurationsdatei (erste existierende wird verwendet)
_CONFIG_SEARCH = [
    os.environ.get('LUNCH_PLANNER_CONFIG', ''),   # Umgebungsvariable
    '/etc/lunch-planner/config.yaml',              # Produktivbetrieb
    os.path.join(BASE_DIR, 'config.yaml'),         # Entwicklung / Fallback
]

# Suchpfade für das Datenverzeichnis
_DATA_SEARCH = [
    os.environ.get('LUNCH_PLANNER_DATA', ''),      # Umgebungsvariable
    '/var/lib/lunch-planner',                      # Produktivbetrieb
    os.path.join(BASE_DIR, 'data'),                # Entwicklung / Fallback
]

# Modulinterne Caches
_config   = None
_data_dir = None


def get_config_path():
    """
    Ermittelt den Pfad zur config.yaml.
    Gibt den ersten existierenden Pfad aus der Suchliste zurück.
    Fällt auf den letzten Eintrag zurück wenn nichts gefunden wird.
    """
    for path in _CONFIG_SEARCH:
        if path and os.path.isfile(path):
            return path
    return _CONFIG_SEARCH[-1]  # Fallback: Projektverzeichnis


def get_config():
    """
    Gibt die gesamte Konfiguration als Dictionary zurück.
    Beim ersten Aufruf wird config.yaml geladen und gecacht.
    """
    global _config
    if _config is None:
        path = get_config_path()
        with open(path, 'r', encoding='utf-8') as f:
            _config = yaml.safe_load(f)
    return _config


def get_base_dir():
    """
    Gibt das Code-Verzeichnis zurück (wo app.py liegt).
    Wird nur für Code-relative Pfade (Templates, Static) verwendet.
    Für Datenpfade immer get_data_dir() verwenden.
    """
    return BASE_DIR


def get_data_dir():
    """
    Ermittelt das Datenverzeichnis und erstellt es bei Bedarf.
    Gibt den ersten existierenden Pfad aus der Suchliste zurück.
    Dadurch liegen Daten im Produktivbetrieb unter /var/lib/lunch-planner/
    und beim lokalen Entwickeln unter data/ im Projektverzeichnis.
    """
    global _data_dir
    if _data_dir is not None:
        return _data_dir

    for path in _DATA_SEARCH:
        if path and os.path.isdir(path):
            _data_dir = path
            return _data_dir

    # Kein vorhandenes Verzeichnis gefunden → Fallback anlegen
    fallback = _DATA_SEARCH[-1]
    os.makedirs(fallback, exist_ok=True)
    _data_dir = fallback
    return _data_dir
