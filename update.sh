#!/usr/bin/env bash
# ── Mittagsplaner – Update-Skript ─────────────────────────────────────────────
# Aktualisiert NUR den Code in /opt/lunch-planner/.
# Konfiguration (/etc/lunch-planner/config.yaml) und
# Daten (/var/lib/lunch-planner/) werden NIEMALS berührt.
#
# Verwendung:
#   cd /tmp && tar -xzf lunch-planner.tar.gz
#   cd lunch-planner
#   chmod +x update.sh
#   ./update.sh
set -e

APP_DIR="/opt/lunch-planner"
SERVICE_USER="lunchplanner"

echo "==> Mittagsplaner-Update"
echo ""

# Sicherstellen dass die Installation existiert
if [ ! -d "$APP_DIR" ]; then
    echo "FEHLER: $APP_DIR nicht gefunden."
    echo "Bitte zuerst setup.sh für die Erstinstallation ausführen."
    exit 1
fi

echo "==> Dienst stoppen"
systemctl stop lunch-planner

echo "==> Code aktualisieren (Konfiguration und Daten bleiben erhalten)"
# rsync kopiert nur Code-Dateien, schließt Konfiguration und Daten explizit aus
rsync -a \
    --exclude='data/'               \
    --exclude='config.yaml'         \
    --exclude='*.pyc'               \
    --exclude='__pycache__/'        \
    --exclude='venv/'               \
    ./ "$APP_DIR/"

chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_DIR"

echo "==> Python-Abhängigkeiten aktualisieren"
sudo -u "$SERVICE_USER" "$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" -q

echo "==> Dienst starten"
systemctl start lunch-planner
sleep 2
systemctl is-active --quiet lunch-planner \
    && echo "✅ Dienst läuft" \
    || (echo "❌ Dienst gestartet nicht – Logs prüfen:"; journalctl -u lunch-planner -n 20 --no-pager)

echo ""
echo "   Logs:    journalctl -u lunch-planner -f"
echo "   Config:  /etc/lunch-planner/config.yaml"
echo "   Daten:   /var/lib/lunch-planner/"
