"""Pop up texts that carry a one-time code, with a Copy button. Never save or log text."""
from html import escape
import re
import time

import dbus
from dbus.mainloop.glib import DBusGMainLoop

from actions import ROOT
from connect import DEVICE, ROOT as DEVICES, SERVICE

NOTIFY = "org.freedesktop.Notifications"
KLIPPER = "org.kde.klipper"
MAX_AGE = 600  # Seconds. Opening Messages replays old texts.
WORD = re.compile(r"\b(?:code|passcode|otp|pin|2fa|one[- ]time|verification|verify)\b", re.I)
# Skip prices, card endings, dates and phone numbers.
# shortcut: digits only, add letters when a real sender needs them
NUMBER = re.compile(r"(?<![\w$€£])(?<!\d[-.,/: ])(?<!ending in )(?<!ending )"
                    r"(?:\d{3}[- ]\d{3}|\d{4,8})(?!\w|[-.,/: ]\d)", re.I)


def find_code(text):
    words = list(WORD.finditer(text))
    numbers = list(NUMBER.finditer(text))
    if not words or not numbers:
        return None
    best = min(numbers, key=lambda n: min(max(n.start() - w.end(), w.start() - n.end()) for w in words))
    return re.sub(r"\D", "", best[0])


class CodeAlerts:
    def __init__(self):
        self.watched = set()
        self.seen = set()
        self.shown = {}
        self.bus = dbus.SessionBus(private=True, mainloop=DBusGMainLoop())
        listen = self.bus.add_signal_receiver
        for signal in ("conversationCreated", "conversationUpdated"):
            listen(self.receive, signal, DEVICE + ".conversations", SERVICE)
        for signal in ("reachableChanged", "pluginsChanged"):
            listen(self.reconnected, signal, DEVICE, SERVICE, path_keyword="path")
        listen(self.copy, "ActionInvoked", NOTIFY, NOTIFY)
        listen(lambda alert, _: self.shown.pop(alert, None), "NotificationClosed", NOTIFY, NOTIFY)

    def watch(self, phones):
        online = {p.id for p in phones if p.supports("sms")}
        for device in online - self.watched:
            # Phone sends new texts only after one request per connection. Thread -1 has no texts.
            self.bus.call_async(SERVICE, f"{DEVICES}/devices/{device}/sms", DEVICE + ".sms", "requestConversation",
                                "xxx", (-1, -1, 1), None, lambda _, device=device: self.watched.discard(device))
        self.watched = online

    def reconnected(self, *_, path):
        self.watched.discard(path.split("/")[-1])

    def receive(self, message):
        _, text, senders, date, kind, _, _, uid, *_ = message
        key = (date, uid)
        if kind != 1 or key in self.seen or time.time() - date / 1000 > MAX_AGE:  # 1 is inbox.
            return
        code = find_code(text)
        if code:
            self.seen.add(key)
            self.show("Code from " + (senders[0][0] if senders else "unknown sender"), text, code)

    def show(self, title, text, code):
        # Transient keeps the text out of Plasma's notification history.
        self.bus.call_async(NOTIFY, "/org/freedesktop/Notifications", NOTIFY, "Notify", "susssasa{sv}i",
                            ("Penguin Link", 0, str(ROOT / "hub.svg"), title, escape(text), ["copy", "Copy " + code],
                             {"desktop-entry": "penguin-link", "transient": True}, 60000),
                            lambda alert: self.shown.update({alert: code}), lambda _: None)

    def copy(self, alert, action):
        code = self.shown.get(alert)
        if code and action == "copy":
            # Klipper can set the clipboard without a focused window. Wayland blocks Qt from that.
            self.bus.call_async(KLIPPER, "/klipper", KLIPPER + ".klipper", "setClipboardContents", "s", (code,),
                                None, lambda _: self.show("Could not copy. Try again or type it.", code, code))
