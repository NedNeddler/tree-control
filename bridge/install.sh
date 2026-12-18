#!/usr/bin/env bash
# Set up the tree bridge as an always-on service on Debian/Ubuntu.
# Run from inside the bridge folder:  bash install.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="$(whoami)"

echo "== Packages"
sudo apt-get update
sudo apt-get install -y python3 python3-venv bluez

echo "== Python environment"
python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q -r "$DIR/requirements.txt"

echo "== Bluetooth on at boot"
sudo systemctl enable --now bluetooth
sudo usermod -aG bluetooth "$USER_NAME" || true

echo "== Service"
sed -e "s|__USER__|$USER_NAME|" -e "s|__DIR__|$DIR|g" "$DIR/tree-bridge.service" \
  | sudo tee /etc/systemd/system/tree-bridge.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now tree-bridge

echo "== Done. Live log:  journalctl -u tree-bridge -f"
