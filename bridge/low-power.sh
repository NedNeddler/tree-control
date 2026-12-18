#!/usr/bin/env bash
# Make the iMac a quiet always-on box: never sleep, screen off, power saving on.
set -euo pipefail

echo "== Never suspend or hibernate"
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target

echo "== Keep running with the lid/screen closed or idle"
sudo mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nIdleAction=ignore\n' | sudo tee /etc/systemd/logind.conf.d/server.conf >/dev/null

echo "== Blank the screen after 1 minute (the display is most of the power draw)"
sudo sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="\(.*\)"/GRUB_CMDLINE_LINUX_DEFAULT="\1 consoleblank=60"/' /etc/default/grub
sudo update-grub

echo "== CPU and device power saving"
sudo apt-get install -y powertop tlp
sudo systemctl enable --now tlp
cat <<'U' | sudo tee /etc/systemd/system/powertop-autotune.service >/dev/null
[Unit]
Description=powertop auto-tune
[Service]
Type=oneshot
ExecStart=/usr/sbin/powertop --auto-tune
[Install]
WantedBy=multi-user.target
U
sudo systemctl enable powertop-autotune

echo "== Done. Reboot to apply. If you use a desktop session, also set its"
echo "   power settings to 'never suspend' and 'screen off after 1 minute'."
