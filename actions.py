"""Local desktop operations. Caller owns clipboard and permission prompts."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import dbus

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "runtime"


def launch(*args):
    env = os.environ.copy()
    if args[0] == "deskflow":
        env["LD_LIBRARY_PATH"] = str(RUNTIME / "lib64")
        env["PATH"] = str(RUNTIME / "bin") + os.pathsep + env["PATH"]
    program = RUNTIME / "bin" / args[0]
    if not program.is_file():
        program = args[0]
    subprocess.Popen([program, *args[1:]], env=env, start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def call(name, path, interface, method, signature="", args=(), timeout=4):
    return dbus.SessionBus().call_blocking(name, path, interface, method, signature, args, timeout=timeout)


def tiles():
    call("org.kde.kglobalaccel", "/component/kwin", "org.kde.kglobalaccel.Component",
         "invokeShortcut", "s", ("Edit Tiles",))


def clipboard():
    call("org.kde.klipper", "/klipper", "org.kde.klipper.klipper", "showKlipperPopupMenu")


def color():
    try:
        value, = call("org.kde.KWin", "/ColorPicker", "org.kde.kwin.ColorPicker", "pick", timeout=120)
        return f"#{value & 0xffffff:06X}"
    except dbus.DBusException as exc:
        if "cancel" in str(exc).lower():
            return ""
        raise


def recognize(path):
    result = subprocess.run([RUNTIME / "bin/tesseract", path, "stdout", "-l", "eng", "--psm", "6"],
                            capture_output=True, text=True, check=True, timeout=45)
    return result.stdout.strip()


def extract():
    with TemporaryDirectory(prefix="penguin-link-text-") as folder:
        image = Path(folder) / "selection.png"
        subprocess.run(["spectacle", "-b", "-n", "-r", "-o", image], timeout=150)
        if not image.exists():
            return None
        return recognize(image)


def mirror():
    scrcpy = RUNTIME / "scrcpy"
    env = dict(os.environ, ADB=str(scrcpy / "adb"), SCRCPY_SERVER_PATH=str(scrcpy / "scrcpy-server"))
    return subprocess.Popen([scrcpy / "scrcpy", "--select-usb", "--no-clipboard-autosync",
                             "--window-title=Penguin Link · Android"], env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def phone_command(device, *args):
    subprocess.run(["kdeconnect-cli", "--device", device, *args], check=True, capture_output=True, timeout=20)


class Awake:
    interface = "org.freedesktop.PowerManagement.Inhibit"
    path = "/org/freedesktop/PowerManagement/Inhibit"

    def __init__(self):
        self.bus = dbus.SessionBus()
        self.cookie = None

    def set(self, enable):
        if enable == (self.cookie is not None):
            return
        invoke = self.bus.get_object("org.freedesktop.PowerManagement", self.path, introspect=False)
        if enable:
            self.cookie = invoke.Inhibit("Penguin Link", "Keep awake", dbus_interface=self.interface,
                                         signature="ss", timeout=3)
        else:
            invoke.UnInhibit(self.cookie, dbus_interface=self.interface, signature="u", timeout=3)
            self.cookie = None
