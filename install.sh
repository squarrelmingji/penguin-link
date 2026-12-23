#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target="$HOME/Applications/G14-Hub"
menu="$HOME/.local/share/applications"
startup="$HOME/.config/autostart"
test -x runtime/scrcpy/scrcpy
test -x runtime/bin/tesseract
install -d -m700 "$target"
mkdir -p "$menu" "$startup"
install -m 644 actions.py connect.py hub.py style.py landscape.py hub.svg android.png "$target"
cp -a runtime "$target/"
sed "s|@DIR@|$target|g" g14-hub.desktop > "$target/g14-hub.desktop"
desktop-file-validate "$target/g14-hub.desktop"
install -m 644 "$target/g14-hub.desktop" "$menu/"
sed '/^Actions=/,$d; /^Exec=/s/$/ --tray/' "$target/g14-hub.desktop" > "$startup/g14-hub.desktop"
desktop-file-validate "$startup/g14-hub.desktop"
