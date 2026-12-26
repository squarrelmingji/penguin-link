# G14 Hub

Open **G14 Hub** in KDE. Desktop groups tools and shortcuts. Phone shows paired Android devices.
Click the tray icon for Phone. Right-click for Desktop, KDE Connect or Quit.
Closing the window keeps the tray running. Disable **G14 Hub** in KDE Autostart to stop launching at login.

## Phone setup

1. Open Phone and scan the QR code for [KDE Connect on Android](https://play.google.com/store/apps/details?id=org.kde.kdeconnect_tp).
2. Connect both devices to the same local network. Open KDE Connect on Android.
3. Click **Pair phone** on the G14. Select your phone in KDE Connect and request pairing. Confirm the correct device on both screens.
4. Enable only the plugins and phone permissions you want. Return to Phone and click **Refresh**.

The hub checks paired phones and tablets every 12 seconds. It reads notifications only when you open Notifications.
KDE Connect manages its own background sync. Review its clipboard and notification settings before sharing sensitive data.
Sending files, sharing the clipboard manually and ringing a phone each require confirmation.
Messages opens KDE Connect SMS. If no texts load within 15 seconds, the Messages row shows how to fix it.
Voice calls are outside this build.

USB mirroring runs [scrcpy](https://github.com/Genymobile/scrcpy) separately. It targets the single USB device, regardless of the selected KDE Connect phone.
USB debugging gives this computer control of the phone. Authorize only your own trusted computer. Disconnect and turn off debugging when done.
The launcher disables scrcpy automatic clipboard sync.

## Desktop

Use Ctrl+1 for Desktop and Ctrl+2 for Phone. Ctrl+K focuses search. Enter opens the first match. Escape clears search.
The tool search accepts names such as FancyZones, OCR and PowerRename. Meta means the Windows key.
Use Shift while dragging a window into an edited tile. Shortcuts opens KDE key bindings.
Color picker and Text extractor copy results to the clipboard. OCR runs locally using English data.
Choose 30 minutes, 1 hour, 2 hours or 4 hours and click Start to pause idle sleep.
The skyline changes to sunrise while Keep awake runs. Stop or quit to restore normal sleep.
KRename previews batch changes. Configure Deskflow separately on each computer before sharing input.

## Local build

Target Fedora 45 x86-64 with KDE Plasma, KDE Connect, Spectacle, Python 3, PySide6, dbus-python,
Tesseract libraries, English language data and the existing My PC launcher.
Run these commands in this worktree.

```sh
./fetch.sh
python3 -m unittest -v
./install.sh
```

Fetch checks signed Fedora RPMs and the pinned scrcpy archive checksum. It extracts private tools under runtime.
Install copies files into ~/Applications/G14-Hub and adds user menu and autostart entries.
Quit the running hub before reinstalling. Private tools need manual updates.
Remove the two g14-hub.desktop entries under ~/.config/autostart and ~/.local/share/applications
and the G14-Hub application directory to uninstall. KDE Connect pairings remain intact.
