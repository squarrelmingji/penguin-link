#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target="$HOME/Applications/Penguin-Link"
menu="$HOME/.local/share/applications"
startup="$HOME/.config/autostart"
test -x runtime/scrcpy/scrcpy
test -x runtime/bin/tesseract
install -d -m700 "$target"
mkdir -p "$menu" "$startup"
install -m 644 actions.py codes.py connect.py hub.py style.py landscape.py hub.svg android.png "$target"
# scrcpy leaves adb running. Replace its file, since a running one cannot be overwritten.
cp -a --remove-destination runtime "$target/"
sed "s|@DIR@|$target|g" penguin-link.desktop | install -T -m 644 /dev/stdin "$target/penguin-link.desktop"
desktop-file-validate "$target/penguin-link.desktop"
install -m 644 "$target/penguin-link.desktop" "$menu/"
sed '/^Actions=/,$d; /^Exec=/s/$/ --tray/' "$target/penguin-link.desktop" | install -T -m 644 /dev/stdin "$startup/penguin-link.desktop"
desktop-file-validate "$startup/penguin-link.desktop"
