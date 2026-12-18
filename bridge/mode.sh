#!/usr/bin/env bash
# Switch the machine between always-on server mode and normal desktop mode.
#   bash mode.sh server    no sleep, screen blanks after 2 min, power saving, tree bridge running
#   bash mode.sh desktop   normal sleep and screen, tree bridge stopped
#   bash mode.sh status    show which mode it's in
set -euo pipefail
SLEEP_TARGETS="sleep.target suspend.target hibernate.target hybrid-sleep.target"
LOGIND=/etc/systemd/logind.conf.d/server.conf

server() {
  sudo systemctl mask $SLEEP_TARGETS
  sudo mkdir -p "$(dirname "$LOGIND")"
  printf '[Login]\nHandleLidSwitch=ignore\nIdleAction=ignore\n' | sudo tee "$LOGIND" >/dev/null
  if ! grep -q consoleblank=120 /etc/default/grub; then
    sudo sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="\(.*\)"/GRUB_CMDLINE_LINUX_DEFAULT="\1 consoleblank=120"/' /etc/default/grub
    sudo update-grub
  fi
  sudo setterm --blank 2 --term /dev/tty1 </dev/tty1 >/dev/tty1 2>/dev/null || true
  if ! command -v powertop >/dev/null; then sudo apt-get install -y powertop tlp; fi
  sudo systemctl enable --now tlp
  sudo powertop --auto-tune >/dev/null 2>&1 || true
  sudo systemctl enable --now tree-bridge 2>/dev/null || echo "(tree bridge not installed yet: run install.sh)"
  echo "Server mode on. Takes full effect after a reboot."
}

desktop() {
  sudo systemctl unmask $SLEEP_TARGETS
  sudo rm -f "$LOGIND"
  if grep -q consoleblank=120 /etc/default/grub; then
    sudo sed -i 's/ consoleblank=120//' /etc/default/grub
    sudo update-grub
  fi
  sudo setterm --blank 0 --term /dev/tty1 </dev/tty1 >/dev/tty1 2>/dev/null || true
  sudo systemctl disable --now tree-bridge 2>/dev/null || true
  echo "Desktop mode on: normal sleep and screen, tree bridge stopped. Reboot to finish."
}

status() {
  if systemctl is-enabled sleep.target 2>/dev/null | grep -q masked; then echo "Mode: server"; else echo "Mode: desktop"; fi
  printf "Tree bridge: "; systemctl is-active tree-bridge 2>/dev/null || true
}

case "${1:-status}" in
  server) server ;;
  desktop) desktop ;;
  status) status ;;
  *) echo "usage: bash mode.sh server|desktop|status"; exit 1 ;;
esac
