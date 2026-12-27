#!/bin/sh
# Install the service unit, the application launcher and its icon for the current user.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
units=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
config=$HOME/.config/phone-remote

mkdir -p "$units" "$data/applications" "$data/icons/hicolor/scalable/apps" "$config"
chmod 700 "$config"
[ -s "$config/token" ] || (umask 077; openssl rand -hex 32 > "$config/token")
sed "s|@ROOT@|$root|" "$root/server/phone-remote.service" > "$units/phone-remote.service"
cp "$root/art/logo.svg" "$data/icons/hicolor/scalable/apps/longarm.svg"
cat > "$data/applications/longarm.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=longarm
Comment=Your PC. Within reach.
Exec=python3 "$root/desktop/longarm.py"
Icon=longarm
Categories=Utility;RemoteAccess;Network;
ENTRY

systemctl --user daemon-reload
systemctl --user enable --now phone-remote
echo "longarm installed. Open it from the application menu."
