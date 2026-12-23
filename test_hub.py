import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtGui import QFont, QIcon, QImage, QPainter
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox
from PySide6.QtCore import Qt
import dbus

import actions
from connect import Phone, read_phones, notifications
from hub import Hub


class FakeConnect:
    def call_blocking(self, service, path, interface, method, signature, args, timeout):
        if method == "devices":
            assert args == (False, True)
            return ["nearby", "phone1", "laptop", "tablet", "bad/path"]
        if method == "loadedPlugins":
            return ["kdeconnect_battery", "kdeconnect_share", "kdeconnect_notifications"]
        if method == "activeNotifications":
            return ["1", "4", "2"]
        if path.endswith("/battery"):
            return dict(hasBattery=True, charge=81, isCharging=True)
        if "/notifications/" in path:
            if path.endswith("/2"):
                raise dbus.DBusException("Already dismissed")
            return dict(appName="Test", title=path[-1], text="Example")
        key = path.split("/")[-1]
        assert key in ("nearby", "phone1", "laptop", "tablet")
        return dict(name=key, type="phone" if key in ("phone1", "nearby") else key,
                    isPaired=key != "nearby", isReachable=key != "tablet")


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setWindowIcon(QIcon(str(actions.ROOT / "hub.svg")))

    def test_device_filter_and_battery(self):
        phone, tablet = read_phones(FakeConnect())
        self.assertEqual(phone.name, "phone1")
        self.assertEqual(phone.status(), "81%  ·  Charging")
        self.assertTrue(phone.supports("share"))
        self.assertFalse(phone.supports("sms"))
        self.assertFalse(tablet.online)
        self.assertEqual(tablet.status(), "Offline")

    def test_notifications(self):
        self.assertEqual(notifications(FakeConnect(), "phone1"), "Test\n4\nExample\n\nTest\n1\nExample")

    def test_ui(self):
        with patch.object(Hub, "refresh"), patch("hub.QSystemTrayIcon.show"), patch("actions.Awake"):
            w = Hub()
            w.show()
            w.update_phones([])
            self.assertFalse(w.guide.isHidden())
            self.assertFalse(w.qr.pixmap().isNull())
            self.assertFalse(any(b.isEnabled() for b in w.phone_actions.values()))
            w.findChild(QLineEdit).setText("color")
            self.assertEqual([b.accessibleName() for b in w.tools if b.isVisible()], ["Color picker"])
            w.page(1)
            w.update_phones(read_phones(FakeConnect()))
            self.assertTrue(w.guide.isHidden())
            self.assertTrue(w.phone_actions["share"].isEnabled())
            self.assertIn("81%", w.tray.toolTip())
            w.choose.setCurrentIndex(1)
            self.assertFalse(w.phone_actions["share"].isEnabled())
            self.assertEqual(w.device_title.text(), "tablet")
            w.update_phones([Phone("mock", "Test", True, ("kdeconnect_clipboard", "kdeconnect_findmyphone"))])
            with patch.object(w, "work") as run, patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel):
                for action in ("findmyphone", "clipboard"):
                    w.phone_actions[action].click()
                run.assert_not_called()
            w.update_phones(None)
            self.assertIsNone(w.device)
            self.assertFalse(any(b.isEnabled() for b in w.phone_actions.values()))
            w.hide()
            w.shutdown()

    def test_color_picker(self):
        with patch("actions.call", return_value=(0xff88aacd,)):
            self.assertEqual(actions.color(), "#88AACD")

    def test_ocr(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "input.png")
            image = QImage(500, 120, QImage.Format_RGB32)
            image.fill(Qt.white)
            with QPainter(image) as p:
                p.setFont(QFont("DejaVu Sans", 38))
                p.drawText(image.rect(), Qt.AlignCenter, "Fedora Desktop")
            self.assertTrue(image.save(path))
            self.assertEqual(actions.recognize(path), "Fedora Desktop")


if __name__ == "__main__":
    unittest.main()
