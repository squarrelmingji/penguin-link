# Penguin Link

A Phone Link style app for Linux. Android phone controls and desktop tools in one window for KDE Plasma.

- **Phone:** battery, text messages, one-time code popups with a Copy button, notifications, file sharing, clipboard, ring and USB screen mirroring.
- **Desktop:** window tiles, quick launcher, screen capture, text extractor, color picker, clipboard history, batch rename and a Keep awake timer.

Penguin Link is a front end. [KDE Connect](https://kdeconnect.kde.org/), [scrcpy](https://github.com/Genymobile/scrcpy),
Tesseract, KRename, Deskflow and KDE tools do the work. This is an independent project. KDE, Google and Microsoft do not endorse it.

## Install

Tested on Fedora 45 x86-64 with KDE Plasma only. You need `dnf`, `curl`, `cpio`, `desktop-file-utils`, KDE Connect,
Spectacle, Dolphin, Python 3, PySide6, dbus-python, Tesseract libraries and Tesseract English data.

```sh
./fetch.sh
python3 -m unittest -v
./install.sh
```

`fetch.sh` downloads Fedora RPMs, checks their signatures and checks the pinned scrcpy archive checksum.
It extracts private tools under `runtime` and changes no system packages.
`install.sh` copies files into `~/Applications/Penguin-Link` and adds menu and autostart entries.
Quit Penguin Link before you reinstall. Private tools need manual updates.

To uninstall, delete `penguin-link.desktop` from `~/.config/autostart` and `~/.local/share/applications`,
then delete `~/Applications/Penguin-Link`. KDE Connect pairings stay.

## Pair a phone

1. Open Phone and scan the QR code for [KDE Connect on Android](https://play.google.com/store/apps/details?id=org.kde.kdeconnect_tp).
2. Connect both devices to the same local network. Open KDE Connect on Android.
3. Click **Pair phone**. Select your phone in KDE Connect and request pairing. Confirm the correct device on both screens.
4. Enable only the plugins and phone permissions you want. Return to Phone and click **Refresh**.

## Use

Click the tray icon for Phone. Right-click for Desktop, KDE Connect or Quit.
Closing the window keeps the tray running. Disable **Penguin Link** in KDE Autostart to stop launching at login.

Use Ctrl+1 for Desktop and Ctrl+2 for Phone. Ctrl+K focuses search. Enter opens the first match. Escape clears search.
Color picker and Text extractor copy results to the clipboard. OCR runs locally using English data.
Keep awake pauses idle sleep for 30 minutes to 4 hours. Stop or quit to restore normal sleep.
KRename previews batch changes. Configure Deskflow separately on each computer before sharing input.

## Messages troubleshooting

Messages opens KDE Connect SMS. If no texts load within 15 seconds, the Messages row suggests what to check.
Allow SMS for KDE Connect in Android settings, then reopen Messages. A slow phone can need longer.
The same SMS access brings one-time code popups. They need Penguin Link running and a code of 4 to 8 digits.
Voice calls are not supported.

Android 17 [can hold back texts with login codes for three hours](https://developer.android.com/about/versions/17/behavior-changes-all).
Then no code popup appears in time. Android exempts companion apps. To register KDE Connect as one,
turn on USB debugging, connect one phone by USB and run this with your computer's Wi-Fi MAC address:

```sh
runtime/scrcpy/adb shell cmd companiondevice associate 0 org.kde.kdeconnect_tp <MAC address>
```

KDE Connect can then read login codes at once and pass them to your computer. Android can also give companion apps extra background rights.
To undo, run the same command with `disassociate`. Tested on one Samsung phone with Android 17. Other phones can need different options.

Android can also hide texts that KDE Connect itself sent. See [KDE bug 523424](https://bugs.kde.org/show_bug.cgi?id=523424) for details and a workaround.

## Privacy and safety

While a phone with the KDE Connect SMS plugin is connected, the app checks new texts for a one-time code.
A text with a code appears on screen for up to a minute, then the app removes it from notification history. The app does not save it.
**Copy** puts the code in the clipboard, so clipboard history keeps it. Other programs you run can read these texts too.
To stop this, turn off the SMS plugin for your phone in KDE Connect. Messages then stops too.

The app checks paired phones and tablets every 12 seconds. It reads notifications only when you open Notifications.
After you open Messages, it asks KDE Connect once for loaded conversations.
The reply includes the latest text and phone numbers in each one. The app checks only if the list is empty, then discards it.
KDE Connect manages its own background sync. Review its clipboard and notification settings before sharing sensitive data.
Sending files, sharing the clipboard manually (text, image or file) and ringing a phone each require confirmation.

USB mirroring targets the single USB device, regardless of the selected KDE Connect phone.
USB debugging gives this computer control of the phone. Authorize only your own trusted computer. Turn debugging off when done.
The launcher disables scrcpy automatic clipboard sync.

## License

[MIT](LICENSE). Tools that `fetch.sh` downloads keep their own licenses.
