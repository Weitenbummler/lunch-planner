# 🍽️ Mittagsplaner

Eine selbst gehostete Web-App zur Planung und Bewertung des Mittagessens – optimiert für die Darstellung auf einem Wandtablet, bedienbar auf Desktop, Tablet und Smartphone.

---

## Funktionsumfang

### Anzeige
- Wochenübersicht des aktuellen Mittagsplans
- Hervorhebung des heutigen Tages
- Anzeige von gesetzlichen Feiertagen und Schulferien je Bundesland
- Navigation zwischen Wochen (Vorwoche / Nächste Woche)
- Automatische Aktualisierung alle 5 Minuten
- Dark Mode (automatisch nach Systemeinstellung oder per URL erzwungen)
- Transparenter Hintergrund für Home Assistant Dashboard-Karten

### Bewertung
- Bewertung des Mittagessens pro konfigurierter Person (z.B. Mama, Papa, Kind)
- Fünf Stufen: 😢 Schlecht · 😕 Nicht so gut · 😐 Ok · 🙂 Gut · 😄 Sehr gut
- Freischaltung ab 15:00 Uhr am Serviertag
- Änderbar bis zu 3 Tage nach dem Serviertag
- Bewertungen gelten dem **Gericht**, nicht dem Tag – mehrfach servierte Gerichte werden korrekt aggregiert

### Gerichte-Bibliothek
- Gerichte anlegen, bearbeiten und kategorisieren
- 11 Kategorien mit Icon: Hauptgericht, Pasta, Suppe, Salat, Vegetarisch, Fisch, Süßspeise, Asiatisch, Grill, Sandwich, Sonstiges
- Durchschnittsbewertung direkt auf der Gerichtekachel sichtbar
- Bewertete Gerichte sind vor versehentlichem Löschen geschützt

### Planer
- Drag & Drop auf Desktop
- Tap-to-Select auf Tablet und Smartphone (Gericht antippen → Tag antippen)
- Langes Drücken auf einen belegten Tag entfernt das Gericht
- Wochen- und Monatsansicht, beliebig weit in die Zukunft planbar
- Vergangene Tage sind gesperrt
- Feiertage und Schulferien werden farblich hervorgehoben

### Statistik
- Monatliche Auswertung pro Person mit Balkendiagramm
- Anzahl Bewertungen, nicht bewertete Tage, Durchschnitt
- **Top-10-Liste** der am besten bewerteten Gerichte (über alle Zeiten)
  - Inklusive Anzahl Bewertungen und Häufigkeit der Zubereitung
- Navigation zwischen Monaten

### Schnittstellen
- **MQTT** (optional): publiziert `today` und `week` als retained JSON-Topics
- **Home Assistant MQTT Discovery** (optional): erstellt automatisch einen Sensor „Mittagessen heute"

---

## Verzeichnisstruktur

```
/opt/lunch-planner/          ← Code (bei Updates vollständig ersetzen)
├── app.py                   ← Flask-Anwendungsfabrik
├── modules/                 ← Business-Logik
│   ├── config.py            ← Konfigurationslader & Pfadverwaltung
│   ├── dishes.py            ← Gerichte-Bibliothek (CRUD)
│   ├── holidays.py          ← Feiertage & Schulferien
│   ├── mqtt_client.py       ← MQTT-Schnittstelle
│   ├── planner.py           ← Wochenplan-Verwaltung
│   └── ratings.py           ← Bewertungssystem & Statistik
├── routes/                  ← Flask-Blueprints (Seiten & API)
│   ├── api.py               ← REST-API (/api/...)
│   ├── display.py           ← Anzeigeseite
│   ├── library.py           ← Gerichte-Bibliothek
│   ├── planner_routes.py    ← Wochenplaner
│   └── stats.py             ← Statistikseite
└── templates/               ← Jinja2-HTML-Templates
    ├── base.html
    ├── display.html
    ├── library.html
    ├── planner.html
    └── stats.html

/etc/lunch-planner/          ← Konfiguration (niemals überschreiben)
└── config.yaml

/var/lib/lunch-planner/      ← Daten (niemals überschreiben)
├── dishes.json              ← Gerichte-Bibliothek
├── plans/                   ← Wochenpläne (YYYY-WXX.json)
├── ratings/                 ← Bewertungen (YYYY-MM-DD.json)
└── cache/                   ← Schulferien-Cache (ferien_BB_YYYY.json)
```

---

## Installation

### Voraussetzungen
- Debian/Ubuntu LXC oder Server
- Python 3.10+
- Internetzugang (für Schulferien-API und pip)

### Erstinstallation

```bash
# Archiv auf den Server übertragen
scp lunch-planner.tar.gz root@<SERVER-IP>:/tmp/

# Auf dem Server entpacken und Setup ausführen
cd /tmp && tar -xzf lunch-planner.tar.gz
cd lunch-planner
chmod +x setup.sh
./setup.sh
```

Das Setup-Skript legt automatisch an:
- Systembenutzer `lunchplanner` (ohne Login-Shell)
- Python venv mit allen Abhängigkeiten
- Verzeichnisse für Code, Konfiguration und Daten
- systemd-Dienst (autostart beim Booten)

### Update (Daten bleiben erhalten)

```bash
cd /tmp && tar -xzf lunch-planner.tar.gz
cd lunch-planner
chmod +x update.sh
./update.sh
```

`update.sh` aktualisiert ausschließlich den Code in `/opt/lunch-planner/`. Konfiguration und alle Daten werden nicht berührt.

---

## Konfiguration

Die Konfigurationsdatei liegt nach der Installation unter `/etc/lunch-planner/config.yaml`.

```yaml
app:
  host: "0.0.0.0"
  port: 5050
  secret_key: "bitte-aendern"   # Zufälligen Wert setzen

region:
  bundesland: "BB"   # Bundesland für Feiertage und Schulferien
                     # Kürzel: BB BE BW BY HB HE HH MV NI NW RP SH SL SN ST TH

planning:
  include_weekend: false   # true = Wochenende in Planung einbeziehen

display:
  show_title: true    # Titel und Datumszeile auf der Anzeigeseite
  show_nav: true      # Navigationsleiste auf der Anzeigeseite
  theme: auto         # auto | light | dark

# Personen die bewerten können (Alias: genau 2 Zeichen)
raters:
  - name: "Mama"
    alias: "Ma"
  - name: "Papa"
    alias: "Pa"
  - name: "Kind 1"
    alias: "K1"

mqtt:
  enabled: false
  broker: "localhost"
  port: 1883
  topic_prefix: "lunch-planner"
  username: ""
  password: ""
  ha_discovery: false
  ha_discovery_prefix: "homeassistant"
```

Nach Änderungen an der Konfiguration:

```bash
systemctl restart lunch-planner
```

---

## URL-Parameter der Anzeigeseite

Die Anzeigeseite (`/`) unterstützt URL-Parameter zur Anpassung ohne Konfigurationsänderung:

| Parameter | Werte | Beschreibung |
|---|---|---|
| `theme` | `dark` / `light` / `auto` | Theme erzwingen |
| `bg` | `transparent` | Transparenter Hintergrund für HA-Karten |
| `title` | `0` / `1` | Titelzeile ein-/ausblenden |
| `nav` | `0` / `1` | Navigationsleiste ein-/ausblenden |
| `year` | z.B. `2026` | Bestimmte Woche anzeigen |
| `week` | z.B. `18` | Bestimmte Woche anzeigen |

Beispiel für eine Home Assistant Webpage-Card (Kiosk-Modus, dunkel, transparent):

```
http://192.168.10.25:5050/?theme=dark&bg=transparent&title=0&nav=0
```

```yaml
# Home Assistant Dashboard
type: webpage
url: http://192.168.10.25:5050/?theme=dark&bg=transparent&title=0&nav=0
aspect_ratio: 100%
```

---

## MQTT-Topics

Wenn MQTT aktiviert ist, werden folgende Topics publiziert (retained):

| Topic | Inhalt |
|---|---|
| `lunch-planner/today` | Heutiges Gericht als JSON oder `null` |
| `lunch-planner/week` | Kompletter Wochenplan als JSON |
| `lunch-planner/status` | `online` / `offline` (Last Will) |

Beispiel `lunch-planner/today`:
```json
{"dish": "Spaghetti Bolognese", "category": "pasta"}
```

---

## REST-API

Alle Endpunkte unter `/api/`, Antworten immer JSON.

| Methode | Endpunkt | Beschreibung |
|---|---|---|
| GET | `/api/dishes` | Alle Gerichte |
| POST | `/api/dishes` | Gericht anlegen |
| PUT | `/api/dishes/<id>` | Gericht bearbeiten |
| DELETE | `/api/dishes/<id>` | Gericht löschen (nur ohne Bewertungen) |
| GET | `/api/dish-averages` | Bewertungsdurchschnitt je Gericht |
| GET | `/api/plan/<year>/<week>` | Wochenplan lesen |
| PUT | `/api/plan/<year>/<week>/<date>` | Gericht einplanen |
| DELETE | `/api/plan/<year>/<week>/<date>` | Gericht aus Plan entfernen |
| GET | `/api/holidays/<year>` | Feiertage und Schulferien |
| POST | `/api/holidays/<year>/refresh` | Schulferien-Cache neu laden |
| GET | `/api/rating/<date>` | Bewertungen eines Tages |
| POST | `/api/rating/<date>/<alias>` | Bewertung speichern |
| GET | `/api/stats/<year>/<month>` | Monatsstatistik |
| GET | `/api/categories` | Alle Kategorien |
| GET | `/api/config` | Öffentliche App-Einstellungen |

---

## Dienst-Verwaltung

```bash
systemctl status lunch-planner    # Status anzeigen
systemctl restart lunch-planner   # Neustart
systemctl stop lunch-planner      # Stoppen
journalctl -u lunch-planner -f    # Logs live verfolgen
```

---

## Datensicherung

Für ein vollständiges Backup genügt es, zwei Verzeichnisse zu sichern:

```bash
# Backup erstellen
tar -czf mittagsplaner-backup-$(date +%Y%m%d).tar.gz \
    /etc/lunch-planner/ \
    /var/lib/lunch-planner/

# Wiederherstellen
tar -xzf mittagsplaner-backup-20260430.tar.gz -C /
```

---

## Technologie

- **Backend:** Python 3 · Flask · pyyaml · holidays · requests · paho-mqtt
- **Frontend:** Tailwind CSS (CDN) · Vanilla JavaScript · Native Drag & Drop API
- **Datenhaltung:** JSON-Dateien (keine Datenbank)
- **Betrieb:** systemd · Python venv
- **Externe Datenquellen:**
  - [holidays](https://pypi.org/project/holidays/) – gesetzliche Feiertage
  - [ferien-api.maxleistner.de](https://ferien-api.maxleistner.de) – Schulferien
