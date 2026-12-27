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
ASK_AGAIN = 60  # Seconds.
WORD = re.compile(r"\b(?:code|passcode|otp|pin|2fa|one[- ]time|verification|verify)\b", re.I)
# Skip prices, card endings, dates, phone numbers and "reply STOP to 12345".
# shortcut: digits only, add letters when a real sender needs them
NUMBER = re.compile(r"(?<![\w$€£*•…])(?<!\.\.)(?<!\d[-.,/: ])(?<!ending in )(?<!ending with )(?<!ending )(?<!\bto )"
                    r"(?:\d{3}[- ]\d{3}|\d{4,8})(?!\w|[-.,/: ]\d)", re.I)
STATED = [re.compile(pattern, re.I) for pattern in (  # Best first.
    WORD.pattern + r"(?:\s+is)?[:\s]*(" + NUMBER.pattern + ")",  # Code: 482913
    "(" + NUMBER.pattern + r")\s+is\s+(?:your|the)\b",  # 482913 is your code
    WORD.pattern + r"(?:[^.!?\n]|\.\S)*?\bis:?\s*(" + NUMBER.pattern + ")",  # Code for account 1234 is 482913
)]


def find_code(text):
    text = text[:1000]  # Long texts make the patterns slow.
    words = list(WORD.finditer(text))
    numbers = list(NUMBER.finditer(text))
    if not words or not numbers:
        return None
    for pattern in STATED:
        if stated := pattern.search(text):
            return re.sub(r"\D", "", stated[1])
    nearest = min(numbers, key=lambda n: min(max(n.start() - w.end(), w.start() - n.end()) for w in words))
    return re.sub(r"\D", "", nearest[0])


class CodeAlerts:
    def __init__(self):
        self.asked = {}
        self.seen = set()
        self.shown = {}
        self.bus = dbus.SessionBus(private=True, mainloop=DBusGMainLoop())
        listen = self.bus.add_signal_receiver
        for signal in ("conversationCreated", "conversationUpdated"):
            listen(self.receive, signal, DEVICE + ".conversations", SERVICE)
        for signal in ("reachableChanged", "pluginsChanged"):
            listen(self.reconnected, signal, DEVICE, SERVICE, path_keyword="path")
        listen(self.copy, "ActionInvoked", NOTIFY, NOTIFY)
        listen(self.closed, "NotificationClosed", NOTIFY, NOTIFY)

    def watch(self, phones):
        # Phone sends new texts only after a request, and forgets it when its link or plugin restarts.
        # KDE Connect here can miss that restart, so ask again. Thread -1 has no texts.
        now = time.monotonic()
        online = {p.id for p in phones if p.supports("sms")}
        self.asked = {device: at for device, at in self.asked.items() if device in online and now - at < ASK_AGAIN}
        for device in online - self.asked.keys():
            self.asked[device] = now
            self.bus.call_async(SERVICE, f"{DEVICES}/devices/{device}/sms", DEVICE + ".sms", "requestConversation",
                                "xxx", (-1, -1, 1), None, lambda _, device=device: self.asked.pop(device, None))

    def reconnected(self, *_, path):
        self.asked.pop(path.split("/")[-1], None)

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
        self.bus.call_async(NOTIFY, "/org/freedesktop/Notifications", NOTIFY, "Notify", "susssasa{sv}i",
                            ("Penguin Link", 0, str(ROOT / "hub.svg"), title, escape(text), ["copy", "Copy " + code],
                             {"desktop-entry": "penguin-link", "transient": True}, 60000),
                            lambda alert: self.shown.update({alert: code}), lambda _: None)

    def closed(self, alert, _):
        if self.shown.pop(alert, None):
            # Plasma keeps expired popups in history, even transient ones. This removes the text.
            self.bus.call_async(NOTIFY, "/org/freedesktop/Notifications", NOTIFY, "CloseNotification", "u", (alert,),
                                None, lambda _: None)

    def copy(self, alert, action):
        code = self.shown.get(alert)
        if code and action == "copy":
            # Klipper can set the clipboard without a focused window. Wayland blocks Qt from that.
            self.bus.call_async(KLIPPER, "/klipper", KLIPPER + ".klipper", "setClipboardContents", "s", (code,),
                                None, lambda _: self.show("Could not copy. Try again or type it.", code, code))
