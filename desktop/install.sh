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
cp "$root/art/icon.svg" "$data/icons/hicolor/scalable/apps/longarm.svg"
cat > "$data/applications/longarm.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=longarm
Comment=Your PC. Within reach.
Exec=python3 "$root/desktop/longarm.py"
Icon=longarm
Categories=Utility;RemoteAccess;Network;
ENTRY

mkdir -p "$data/kio/servicemenus"
cat > "$data/kio/servicemenus/longarm-send.desktop" <<MENU
[Desktop Entry]
Type=Service
X-KDE-ServiceTypes=KonqPopupMenu/Plugin
MimeType=all/allfiles;
Actions=send;

[Desktop Action send]
Name=Send to phone (longarm)
Name[ru]=Отправить на телефон (longarm)
Name[et]=Saada telefoni (longarm)
Icon=longarm
Exec=python3 "$root/desktop/longarm.py" --send %F
MENU
chmod +x "$data/kio/servicemenus/longarm-send.desktop"

systemctl --user daemon-reload
systemctl --user enable --now phone-remote
echo "longarm installed. Open it from the application menu."
