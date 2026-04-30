"""
modules/mqtt_client.py – MQTT-Schnittstelle

Veröffentlicht den aktuellen Wochenplan und das heutige Gericht
als MQTT-Nachrichten. Unterstützt optional Home Assistant
MQTT Discovery für automatische Sensor-Erkennung.

Konfigurierte Topics (Prefix aus config.yaml, Standard: 'lunch-planner'):
  {prefix}/today   – Heutiges Gericht als JSON  (retained)
  {prefix}/week    – Kompletter Wochenplan       (retained)
  {prefix}/status  – 'online' / 'offline'       (retained, Last Will)

Home Assistant Discovery (wenn ha_discovery: true):
  homeassistant/sensor/lunch_planner_today/config
"""

import json
import logging
import threading

import paho.mqtt.client as mqtt

logger = logging.getLogger(__name__)


class MQTTClient:
    """Verwaltet die MQTT-Verbindung und das Veröffentlichen von Nachrichten."""

    def __init__(self, config):
        """
        Initialisiert den Client mit den Einstellungen aus config.yaml.
        Die Verbindung wird erst durch start() hergestellt.
        """
        self.config    = config
        self.prefix    = config.get('topic_prefix', 'lunch-planner')
        self.connected = False
        self._lock     = threading.Lock()  # Thread-Sicherheit beim Publishen

        # Paho MQTT Client mit aktueller Callback-API initialisieren
        self.client = mqtt.Client(
            client_id='lunch-planner',
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        )

        # Authentifizierung setzen, wenn konfiguriert
        if config.get('username'):
            self.client.username_pw_set(
                config['username'], config.get('password', '')
            )

        # Callbacks registrieren
        self.client.on_connect    = self._on_connect
        self.client.on_disconnect = self._on_disconnect

        # Last Will: wird vom Broker gesendet wenn die Verbindung unerwartet abbricht
        self.client.will_set(
            f'{self.prefix}/status', 'offline', retain=True
        )

    def start(self):
        """Verbindet mit dem Broker und startet den Netzwerk-Loop im Hintergrund."""
        try:
            self.client.connect(
                self.config.get('broker', 'localhost'),
                self.config.get('port', 1883),
                keepalive=60,
            )
            self.client.loop_start()  # Eigener Thread für Netzwerkkommunikation
        except Exception as e:
            logger.error(f'MQTT Verbindung fehlgeschlagen: {e}')

    def stop(self):
        """Trennt die Verbindung sauber (wird von atexit aufgerufen)."""
        self._publish_raw('status', 'offline')
        self.client.loop_stop()
        self.client.disconnect()

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        """Callback bei erfolgreicher Verbindung."""
        if reason_code == 0:
            self.connected = True
            self._publish_raw('status', 'online')
            logger.info('MQTT verbunden')
        else:
            logger.warning(f'MQTT Verbindungsfehler: {reason_code}')

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code=None, properties=None):
        """Callback bei Verbindungstrennung."""
        self.connected = False
        logger.info('MQTT getrennt')

    def _publish_raw(self, topic, payload, retain=True):
        """
        Veröffentlicht eine Nachricht unter {prefix}/{topic}.
        Dicts und Listen werden automatisch als JSON serialisiert.
        """
        full_topic = f'{self.prefix}/{topic}'
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload, ensure_ascii=False)
        with self._lock:
            self.client.publish(full_topic, payload, retain=retain)

    def publish_week(self, plan, dishes_map):
        """
        Veröffentlicht den vollständigen Wochenplan unter {prefix}/week.
        Enthält für jeden beplanten Tag Gerichtname und Kategorie.
        """
        payload = {'year': plan.get('year'), 'week': plan.get('week'), 'days': {}}
        for date_str, day in plan.get('days', {}).items():
            dish = dishes_map.get(day.get('dish_id', ''))
            if dish:
                payload['days'][date_str] = {
                    'dish':     dish['name'],
                    'category': dish['category'],
                }
        self._publish_raw('week', payload)

    def publish_today(self, today_str, plan, dishes_map):
        """
        Veröffentlicht das heutige Gericht unter {prefix}/today.
        Payload ist null (JSON) wenn kein Gericht geplant ist.
        """
        day  = plan.get('days', {}).get(today_str)
        if day:
            dish    = dishes_map.get(day.get('dish_id', ''))
            payload = {'dish': dish['name'], 'category': dish['category']} if dish else None
        else:
            payload = None
        self._publish_raw('today', json.dumps(payload, ensure_ascii=False))

    def publish_ha_discovery(self):
        """
        Sendet Home Assistant MQTT Discovery-Nachrichten.
        HA erkennt den Sensor automatisch und erstellt eine Entität.
        """
        prefix = self.config.get('ha_discovery_prefix', 'homeassistant')
        # Sensor-Konfiguration für 'Mittagessen heute'
        config = {
            'name':           'Mittagessen heute',
            'unique_id':      'lunch_planner_today',
            'state_topic':    f'{self.prefix}/today',
            'value_template': '{{ value_json.dish if value_json else "Nicht geplant" }}',
            'icon':           'mdi:food',
        }
        self._publish_raw(
            f'../{prefix}/sensor/lunch_planner_today/config',
            config,
        )
