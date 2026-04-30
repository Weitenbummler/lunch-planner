"""
app.py – Flask-Anwendungsfabrik (Application Factory)

Erstellt die Flask-App, registriert alle Blueprints, richtet
Jinja2-Filter für deutsche Datumsdarstellung ein und startet
optional den MQTT-Client.
"""

import logging
from flask import Flask
from modules.config import get_config
from routes.display import display_bp
from routes.library import library_bp
from routes.planner_routes import planner_bp
from routes.api import api_bp

# Logging: Zeitstempel + Level + Modulname in der Systemd-Journalausgabe
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)

# Deutsche Wochentag- und Monatsnamen für Jinja2-Filter
DE_WEEKDAYS       = ['Montag','Dienstag','Mittwoch','Donnerstag','Freitag','Samstag','Sonntag']
DE_WEEKDAYS_SHORT = ['Mo','Di','Mi','Do','Fr','Sa','So']
DE_MONTHS         = ['Januar','Februar','März','April','Mai','Juni',
                     'Juli','August','September','Oktober','November','Dezember']


def create_app():
    """Erstellt und konfiguriert die Flask-Anwendung."""
    app = Flask(__name__)
    cfg = get_config()
    app.secret_key = cfg['app'].get('secret_key', 'dev-secret')

    # ── Blueprints registrieren ──────────────────────────────────────────
    app.register_blueprint(display_bp)                          # / Anzeigeseite
    app.register_blueprint(library_bp, url_prefix='/bibliothek')  # Gerichte-Bibliothek
    app.register_blueprint(planner_bp, url_prefix='/planer')      # Wochenplaner
    app.register_blueprint(api_bp,     url_prefix='/api')          # REST-API

    # Statistik-Seite als eigene URL
    from routes.stats import stats_bp
    app.register_blueprint(stats_bp, url_prefix='/statistik')

    # ── Jinja2-Filter für deutsche Datumsdarstellung ─────────────────────
    @app.template_filter('de_wochentag')
    def de_wochentag(d):
        """date-Objekt → 'Montag', 'Dienstag', …"""
        return DE_WEEKDAYS[d.weekday()]

    @app.template_filter('de_wochentag_kurz')
    def de_wochentag_kurz(d):
        """date-Objekt → 'Mo', 'Di', …"""
        return DE_WEEKDAYS_SHORT[d.weekday()]

    @app.template_filter('de_datum')
    def de_datum(d):
        """date-Objekt → '28. April 2026'"""
        return f"{d.day}. {DE_MONTHS[d.month - 1]} {d.year}"

    @app.template_filter('de_datum_kurz')
    def de_datum_kurz(d):
        """date-Objekt → '28.04.2026'"""
        return d.strftime('%d.%m.%Y')

    @app.template_filter('de_monat')
    def de_monat(d):
        """date-Objekt → 'April 2026'"""
        return f"{DE_MONTHS[d.month - 1]} {d.year}"

    # ── MQTT-Client starten (optional, wenn in config.yaml aktiviert) ────
    mqtt_cfg = cfg.get('mqtt', {})
    if mqtt_cfg.get('enabled', False):
        from modules.mqtt_client import MQTTClient
        mqtt_client = MQTTClient(mqtt_cfg)
        mqtt_client.start()
        # Client in der App-Konfiguration ablegen, damit Routen darauf zugreifen können
        app.config['MQTT_CLIENT'] = mqtt_client
        # Sauberes Trennen beim Beenden der Anwendung
        import atexit
        atexit.register(mqtt_client.stop)

    return app


if __name__ == '__main__':
    # Direktstart (z.B. zum Testen) – im Produktivbetrieb startet systemd die App
    application = create_app()
    cfg = get_config()
    application.run(
        host=cfg['app'].get('host', '0.0.0.0'),
        port=cfg['app'].get('port', 5050),
        debug=cfg['app'].get('debug', False),
    )
