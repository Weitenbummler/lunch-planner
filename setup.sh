#!/usr/bin/env bash
# ── Mittagsplaner – Erstinstallation ──────────────────────────────────────────
# Führt eine vollständige Erstinstallation durch.
# Für spätere Updates nur update.sh verwenden – niemals dieses Skript!
set -e

APP_DIR="/opt/lunch-planner"    # Code
CFG_DIR="/etc/lunch-planner"    # Konfiguration
DATA_DIR="/var/lib/lunch-planner" # Daten (Gerichte, Pläne, Bewertungen)
SERVICE_USER="lunchplanner"
PYTHON="python3"

echo "==> Paketquellen aktualisieren"
apt-get update -qq

echo "==> Python und pip installieren"
apt-get install -y -qq python3 python3-pip python3-venv

echo "==> Benutzer anlegen (ohne Login-Shell)"
if ! id -u "$SERVICE_USER" &>/dev/null; then
    useradd -r -s /bin/false -d "$APP_DIR" "$SERVICE_USER"
fi

# ── Code-Verzeichnis ─────────────────────────────────────────────────────────
echo "==> Code-Verzeichnis anlegen: $APP_DIR"
mkdir -p "$APP_DIR"
# Nur Code und Templates kopieren – keine Daten, keine Konfiguration
rsync -a --exclude='data/' --exclude='config.yaml' --exclude='*.pyc' \
    --exclude='__pycache__/' ./ "$APP_DIR/"
chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_DIR"

# ── Konfigurationsverzeichnis ────────────────────────────────────────────────
echo "==> Konfigurationsverzeichnis anlegen: $CFG_DIR"
mkdir -p "$CFG_DIR"
if [ ! -f "$CFG_DIR/config.yaml" ]; then
    echo "    config.yaml wird angelegt (Erstinstallation)"
    cp ./config.yaml "$CFG_DIR/config.yaml"
    chown "$SERVICE_USER:$SERVICE_USER" "$CFG_DIR/config.yaml"
    chmod 640 "$CFG_DIR/config.yaml"
else
    echo "    config.yaml bereits vorhanden – wird NICHT überschrieben"
fi

# ── Datenverzeichnis ─────────────────────────────────────────────────────────
echo "==> Datenverzeichnis anlegen: $DATA_DIR"
mkdir -p "$DATA_DIR/plans" "$DATA_DIR/ratings" "$DATA_DIR/cache"

# Vorhandene Daten aus altem Format migrieren (data/ im Projektverzeichnis)
if [ -d "./data" ]; then
    echo "    Migriere vorhandene Daten aus ./data/ ..."
    [ -f "./data/dishes.json" ]     && cp -n "./data/dishes.json" "$DATA_DIR/dishes.json"
    [ -d "./data/plans" ]           && cp -n ./data/plans/*.json "$DATA_DIR/plans/" 2>/dev/null || true
    [ -d "./data/ratings" ]         && cp -n ./data/ratings/*.json "$DATA_DIR/ratings/" 2>/dev/null || true
    [ -d "./data/cache" ]           && cp -n ./data/cache/*.json "$DATA_DIR/cache/" 2>/dev/null || true
fi

# Leere dishes.json anlegen falls noch nicht vorhanden
[ -f "$DATA_DIR/dishes.json" ] || echo "[]" > "$DATA_DIR/dishes.json"

chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR"

# ── Python venv und Abhängigkeiten ───────────────────────────────────────────
echo "==> Python venv erstellen"
sudo -u "$SERVICE_USER" $PYTHON -m venv "$APP_DIR/venv"

echo "==> Abhängigkeiten installieren"
sudo -u "$SERVICE_USER" "$APP_DIR/venv/bin/pip" install --upgrade pip -q
sudo -u "$SERVICE_USER" "$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" -q

# ── systemd-Dienst ───────────────────────────────────────────────────────────
echo "==> systemd-Dienst installieren"
cp "$APP_DIR/lunch-planner.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable lunch-planner
systemctl restart lunch-planner

echo ""
echo "✅ Installation abgeschlossen!"
echo ""
echo "   Verzeichnisse:"
echo "   Code:          $APP_DIR"
echo "   Konfiguration: $CFG_DIR/config.yaml"
echo "   Daten:         $DATA_DIR"
echo ""
PORT=$(grep 'port:' "$CFG_DIR/config.yaml" 2>/dev/null | awk '{print $2}' || echo "5050")
echo "   App erreichbar unter: http://$(hostname -I | awk '{print $1}'):${PORT}"
echo ""
echo "   Status:  systemctl status lunch-planner"
echo "   Logs:    journalctl -u lunch-planner -f"
echo "   Update:  ./update.sh"
