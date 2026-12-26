"""Read paired phones from KDE Connect. Keep notification text out of background checks."""
from dataclasses import dataclass
import re

import dbus

SERVICE = "org.kde.kdeconnect"
ROOT = "/modules/kdeconnect"
DEVICE = SERVICE + ".device"


@dataclass(frozen=True)
class Phone:
    id: str
    name: str
    online: bool
    plugins: tuple = ()
    charge: int | None = None
    charging: bool = False

    def supports(self, plugin):
        return self.online and ("kdeconnect_" + plugin) in self.plugins

    def status(self):
        if not self.online:
            return "Offline"
        if self.charge is None:
            return "Connected"
        return f"{self.charge}%  ·  " + ("Charging" if self.charging else "Connected")


def read_phones(bus):
    def call(path, interface, method, signature="", args=()):
        return bus.call_blocking(SERVICE, path, interface, method, signature, args, timeout=2)

    def properties(path, interface):
        return call(path, dbus.PROPERTIES_IFACE, "GetAll", "s", (interface,))

    phones = []
    for device in call(ROOT, SERVICE + ".daemon", "devices", "bb", (False, True)):
        if not re.fullmatch(r"[A-Za-z0-9_]+", device):
            continue
        path = ROOT + "/devices/" + device
        try:
            info = properties(path, DEVICE)
            if not info.get("isPaired") or info.get("type") not in ("phone", "tablet"):
                continue
            online = bool(info["isReachable"])
            plugins = tuple(map(str, call(path, DEVICE, "loadedPlugins"))) if online else ()
        except dbus.DBusException:
            continue  # Device disappeared during refresh.
        battery = {}
        if "kdeconnect_battery" in plugins:
            try:
                battery = properties(path + "/battery", DEVICE + ".battery")
            except dbus.DBusException:
                pass
        charge = int(battery.get("charge", -1))
        name = " ".join(str(info["name"]).split())[:64] or "Phone"
        phones.append(Phone(str(device), name, online, plugins,
                            charge if battery.get("hasBattery", True) and 0 <= charge <= 100 else None,
                            bool(battery.get("isCharging"))))
    return sorted(phones, key=lambda p: (not p.online, p.name.lower(), p.id))


def has_texts(bus, device):
    return bool(bus.call_blocking(SERVICE, ROOT + "/devices/" + device, DEVICE + ".conversations",
                                  "activeConversations", "", (), timeout=2))


def notifications(bus, device):
    path = ROOT + "/devices/" + device + "/notifications"
    interface = DEVICE + ".notifications"
    ids = bus.call_blocking(SERVICE, path, interface, "activeNotifications", "", (), timeout=2)
    messages = []
    for key in sorted((str(i) for i in ids if i.isdigit()), key=int, reverse=True)[:40]:
        try:
            n = bus.call_blocking(SERVICE, path + "/" + key, dbus.PROPERTIES_IFACE,
                                  "GetAll", "s", (interface + ".notification",), timeout=2)
        except dbus.DBusException:
            continue
        messages.append("\n".join(str(n[k]) for k in ("appName", "title", "text") if n.get(k)))
    return "\n\n".join(messages) or "No phone notifications."
