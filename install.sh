#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target="$HOME/Applications/Tandem-Deck"
menu="$HOME/.local/share/applications"
startup="$HOME/.config/autostart"
test -x runtime/scrcpy/scrcpy
test -x runtime/bin/tesseract
install -d -m700 "$target"
mkdir -p "$menu" "$startup"
install -m 644 actions.py connect.py hub.py style.py landscape.py hub.svg android.png "$target"
cp -a runtime "$target/"
sed "s|@DIR@|$target|g" tandem-deck.desktop > "$target/tandem-deck.desktop"
desktop-file-validate "$target/tandem-deck.desktop"
install -m 644 "$target/tandem-deck.desktop" "$menu/"
sed '/^Actions=/,$d; /^Exec=/s/$/ --tray/' "$target/tandem-deck.desktop" > "$startup/tandem-deck.desktop"
desktop-file-validate "$startup/tandem-deck.desktop"
