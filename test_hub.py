import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6 import QtGui
from PySide6.QtGui import QFont, QIcon, QImage, QPainter, QTextDocumentFragment
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QLineEdit, QMessageBox
from PySide6.QtCore import QEvent, QMimeData, Qt
from PySide6.QtTest import QTest
import dbus

import actions
from codes import CodeAlerts, find_code
from connect import Phone, has_texts, read_phones, notifications
from hub import Hub, NO_TEXTS, SMS_TEXT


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
            with patch.object(w, "work") as run, patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                QApplication.clipboard().clear()
                w.phone_actions["clipboard"].click()
                mime = QMimeData()
                mime.setData("text/uri-list", b"")
                mime.setText("Example")
                QApplication.clipboard().setMimeData(mime)
                w.phone_actions["clipboard"].click()
                run.assert_not_called()
                QApplication.clipboard().setText("Example")
                w.phone_actions["clipboard"].click()
                run.assert_called_once()
            w.update_phones(None)
            self.assertIsNone(w.device)
            self.assertFalse(any(b.isEnabled() for b in w.phone_actions.values()))
            w.hide()
            w.shutdown()

    def test_no_texts_hint(self):
        bus = Mock()
        for threads, found in (([], False), (["thread"], True)):
            bus.call_blocking.return_value = threads
            self.assertIs(has_texts(bus, "one"), found)
        self.assertEqual(bus.call_blocking.call_args.args[:4], (
            "org.kde.kdeconnect", "/modules/kdeconnect/devices/one",
            "org.kde.kdeconnect.device.conversations", "activeConversations"))
        with patch.object(Hub, "refresh"), patch("hub.QSystemTrayIcon.show"), patch("actions.Awake"):
            w = Hub()
            phones = [Phone("one", "One", True, ("kdeconnect_sms",)), Phone("two", "Two", True, ("kdeconnect_sms",))]
            w.refresh = lambda: w.update_phones(phones)
            w.refresh()
            w.page(1)
            w.show()
            sms = w.phone_actions["sms"]
            hint = sms.findChild(QLabel, "muted")
            with patch.object(w, "launch") as launch, patch("hub.QTimer.singleShot") as later:
                sms.click()
                launch.assert_called_once_with("kdeconnect-sms", "--device", "one")
                check = later.call_args.args[1]
            with patch.object(w, "work", side_effect=lambda run, done, fail: done(False)):
                check()
            self.assertEqual(hint.text(), NO_TEXTS)
            self.assertEqual(sms.accessibleDescription(), NO_TEXTS)
            for width in (560, 866, 986):
                w.resize(width, 490)
                QTest.qWait(25)
                self.assertGreaterEqual(hint.height(), hint.heightForWidth(hint.width()), width)
            w.choose.setCurrentIndex(1)
            self.assertEqual(hint.text(), SMS_TEXT)
            w.choose.setCurrentIndex(0)
            with patch.object(w, "work", side_effect=lambda run, done, fail: fail()):
                check()
            self.assertEqual(hint.text(), NO_TEXTS)
            with patch.object(w, "work", side_effect=lambda run, done, fail: done(True)):
                w.check_texts("two")
                self.assertEqual(hint.text(), NO_TEXTS)
                check()
            self.assertEqual(hint.text(), SMS_TEXT)
            w.hide()
            w.shutdown()

    def test_find_code(self):
        for text, code in {
            "Your verification code is: 482913": "482913",
            "G-482913 is your Google verification code.": "482913",
            "482 913 is your login code. Don't share it.": "482913",
            "WhatsApp code: 482-913": "482913",
            "Card ending 1234. Your one-time code is 5678": "5678",
            "Your code for card ending in 1234 is 482913": "482913",
            "482913 is your bank security code for card ****1234": "482913",
            "Your OTP 482913 for transaction ID: 987654": "482913",
            "482913 is your code for order: 55512": "482913",
            "Your code for order 55512 is 482913": "482913",
            "482913 is your PayPal security code. Don't share this code. Text HELP to 72975": "482913",
            "Use OTP 4829 to pay $1500.00. Not you? Call 800-555-1234": "4829",
            "Code 482913. Not you? Call (800) 555-1234.": "482913",
            "Your code is 482913.\n@example.com #482913": "482913",
            "Meet at 1830": None,
            "Use code SAVE20 by 2026-12-31": None,
            "Zip code? Call 8005551234": None,
            "Use code HOLIDAY. Reply STOP to 78787": None,
        }.items():
            self.assertEqual(find_code(text), code, text)

    def test_code_alerts(self):
        with patch("codes.dbus.SessionBus") as bus, patch("codes.DBusGMainLoop"):
            alerts = CodeAlerts()
        call = bus.return_value.call_async
        phone = Phone("one", "One", True, ("kdeconnect_sms",))
        alerts.watch([phone, Phone("two", "Two", True)])
        alerts.watch([phone])
        self.assertEqual([c.args[1] for c in call.call_args_list], ["/modules/kdeconnect/devices/one/sms"])
        alerts.reconnected(True, path="/modules/kdeconnect/devices/one")
        alerts.watch([phone])
        self.assertEqual(call.call_count, 2)
        call.call_args.args[7](None)  # Failed request runs again.
        alerts.watch([phone])
        self.assertEqual(call.call_count, 3)
        with patch("codes.time.monotonic", return_value=time.monotonic() + 61):  # Phone can forget silently.
            alerts.watch([phone])
        self.assertEqual(call.call_count, 4)
        call.reset_mock()

        def text(body, uid, kind=1, age=0):
            alerts.receive((1, body, [("12345",)], int((time.time() - age) * 1000), kind, 0, 7, uid, 1, []))
        text("Your code is 482913", 1, kind=2)
        text("Your code is 482913", 2, age=700)
        text("Lunch?", 3)
        call.assert_not_called()
        with patch("codes.time.time", return_value=1000):
            for _ in range(2):  # Reopening Messages repeats texts.
                text("<b>Your code is 482913", 4)
        call.assert_called_once()
        args = call.call_args.args
        self.assertEqual(args[5][3:6], ("Code from 12345", "&lt;b&gt;Your code is 482913", ["copy", "Copy 482913"]))
        args[6](9)
        call.reset_mock()
        alerts.copy(8, "copy")  # Another app's popup.
        call.assert_not_called()
        alerts.copy(9, "copy")
        self.assertEqual(call.call_args.args[3:6], ("setClipboardContents", "s", ("482913",)))
        alerts.closed(9, 1)
        self.assertEqual(call.call_args.args[3:6], ("CloseNotification", "u", (9,)))
        call.reset_mock()
        alerts.closed(9, 3)
        call.assert_not_called()

    def test_phone_text(self):
        with patch.object(Hub, "refresh"), patch("hub.QSystemTrayIcon.show"), patch("actions.Awake"):
            w = Hub()
            w.page(1)
            w.show()
            for name in ("Tom & Jerry", "Tom <b>Jerry"):
                phone = Phone("one", name, True, ("kdeconnect_findmyphone",))
                w.update_phones([phone])
                with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel) as ask:
                    w.phone_actions["findmyphone"].click()
                for text in (ask.call_args.args[2], w.device_title.toolTip(), w.tabs.button(1).toolTip()):
                    self.assertTrue(QtGui.Qt.mightBeRichText(text))
                    self.assertIn(name, QTextDocumentFragment.fromHtml(text).toPlainText())
                self.assertIn(name, w.tray.toolTip())  # Plasma shows this one as plain text.
            with patch.object(QDialog, "exec"):
                w.show_alerts(phone, "Private")
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertEqual(w.findChildren(QDialog), [])
            w.hide()
            w.shutdown()

    def test_keyboard_and_layouts(self):
        with patch.object(Hub, "refresh"), patch("hub.QSystemTrayIcon.show"), patch("actions.Awake"):
            w = Hub()
            w.show()
            w.update_phones([])
            QTest.qWait(30)
            QTest.keyClick(w, Qt.Key_2, Qt.ControlModifier)
            self.assertEqual(w.stack.currentIndex(), 1)
            self.assertTrue(w.guide.isVisible())
            self.assertFalse(any(item.isVisible() for item in w.phone_actions.values()))
            QTest.keyClick(w, Qt.Key_K, Qt.ControlModifier)
            self.assertTrue(w.search.hasFocus())
            QTest.keyClicks(w.search, "fancyzones")
            with patch.object(w, "overlay") as run:
                QTest.keyClick(w.search, Qt.Key_Return)
                run.assert_called_once_with(actions.tiles)
            QTest.keyClick(w.search, Qt.Key_Escape)
            self.assertTrue(all(t.isVisible() for t in w.tools))
            for width in (560, 865, 866, 986, 1600):
                w.resize(width, 700)
                for i in (0, 1):
                    w.page(i)
                    QTest.qWait(25)
                    self.assertEqual(w.stack.currentWidget().horizontalScrollBar().maximum(), 0, (width, i))
            w.update_phones([Phone("id", "A very long phone name " * 3, False)])
            self.assertFalse(w.guide.isVisible())
            self.assertFalse(any(b.isVisible() for b in w.phone_actions.values()))
            self.assertTrue(w.usb.isVisible())
            w.hide()
            w.shutdown()

    def test_timer(self):
        with patch.object(Hub, "refresh"), patch("hub.QSystemTrayIcon.show"), patch("actions.Awake"):
            w = Hub()
            w.awake.cookie = None
            w.minutes = 120
            w.awake_btn.click()
            w.awake.set.assert_called_with(True)
            self.assertTrue(w.sky.sunrise)
            self.assertEqual(w.sleep_timer.interval(), 7200000)
            self.assertTrue(w.duration.isHidden())
            w.sleep_timer.start(1)
            QTest.qWait(35)
            w.awake.set.assert_called_with(False)
            self.assertFalse(w.sky.sunrise)
            self.assertFalse(w.duration.isHidden())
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
