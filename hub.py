#!/usr/bin/python3
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from html import escape
from pathlib import Path

import dbus
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, QSize, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from PySide6.QtGui import QDesktopServices, QIcon, QPainter, QPixmap, QColor, QFont
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QStackedWidget,
    QSystemTrayIcon, QVBoxLayout, QWidget)

import actions
from connect import read_phones, notifications
from style import icon, theme

APP_ID = "local.g14.Hub"


def label(text, role="", wrap=False):
    item = QLabel()
    item.setObjectName(role)
    item.setTextFormat(Qt.PlainText)
    item.setText(text)
    item.setWordWrap(wrap)
    return item


def button(text, callback, role=""):
    item = QPushButton(text)
    item.setObjectName(role)
    item.setCursor(Qt.PointingHandCursor)
    item.clicked.connect(lambda: callback())
    return item


def section(parent, horizontal=False):
    frame = QFrame()
    frame.setObjectName("card")
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(frame)
    layout.setContentsMargins(18, 15, 18, 15)
    layout.setSpacing(10)
    parent.addWidget(frame)
    return layout


def with_bus(function, *args):
    bus = dbus.SessionBus(private=True)
    try:
        return function(bus, *args)
    finally:
        bus.close()


class Hub(QMainWindow):
    completed = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("G14 Hub")
        self.resize(1020, 790)
        self.setMinimumSize(850, 570)
        self.pool = ThreadPoolExecutor(max_workers=3)
        self.completed.connect(self.finish)
        self.colors, css = theme(self.palette().window().color().lightness() < 128)
        self.setStyleSheet(css)
        self.phones = []
        self.device = None
        self.pending = False
        self.awake = actions.Awake()
        self.sleep_timer = QTimer(self, singleShot=True)
        self.sleep_timer.timeout.connect(lambda: self.set_awake(False))
        self.mirror_process = None
        shell = QWidget()
        shell.setObjectName("surface")
        self.setCentralWidget(shell)
        body = QHBoxLayout(shell)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(192)
        body.addWidget(rail)
        sidebar = QVBoxLayout(rail)
        sidebar.setContentsMargins(14, 26, 14, 23)
        sidebar.setSpacing(7)
        brand = QHBoxLayout()
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(36, 36))
        brand.addWidget(logo)
        brand.addWidget(label("G14 Hub", "brand"), 1)
        sidebar.addLayout(brand)
        sidebar.addSpacing(28)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.tabs = QButtonGroup(self)
        for i, (name, caption) in enumerate([("tools", "Desktop"), ("phone", "Phone")]):
            b = button("  " + caption, partial(self.page, i), "nav")
            b.setCheckable(True)
            b.setIcon(icon(name))
            b.setIconSize(QSize(19, 19))
            self.tabs.addButton(b, i)
            sidebar.addWidget(b)
        sidebar.addStretch()
        sidebar.addWidget(label("KDE CONNECT", "caption"))
        self.connection = label("Checking…", wrap=True)
        self.detail = label("", "caption", True)
        sidebar.addWidget(self.connection)
        sidebar.addWidget(self.detail)
        self.desktop()
        self.phone_page()
        self.page(0)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu(self)
        for text, action in [("Desktop tools", lambda: self.open_page(0)),
                             ("Phone dashboard", lambda: self.open_page(1)),
                             ("KDE Connect", lambda: self.launch("kdeconnect-app"))]:
            self.menu.addAction(text).triggered.connect(action)
        self.menu.addSeparator()
        self.menu.addAction("Quit G14 Hub").triggered.connect(QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.clicked_tray)
        self.tray.setToolTip("G14 Hub")
        self.tray.show()
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start(12000)
        self.refresh()
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def page(self, i):
        self.tabs.button(i).setChecked(True)
        self.stack.setCurrentIndex(i)
        if i == 1:
            self.refresh()

    def open_page(self, i):
        self.page(i)
        self.showNormal() if self.isMinimized() else self.show()
        self.raise_()
        self.activateWindow()

    def clicked_tray(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_page(1)

    def shutdown(self):
        self.tray.hide()
        self.pool.shutdown(wait=False, cancel_futures=True)
        if self.awake.cookie is not None:
            self.awake.set(False)

    def closeEvent(self, event):
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            event.ignore()
        else:
            QApplication.quit()

    def work(self, function, success, error):
        future = self.pool.submit(function)
        future.add_done_callback(lambda result: self.completed.emit(result, (success, error)))

    @Slot(object, object)
    def finish(self, future, callbacks):
        try:
            value = future.result()
        except Exception as exc:
            print(type(exc).__name__, file=sys.stderr)
            callbacks[1]()
        else:
            callbacks[0](value)

    def message(self, text):
        self.statusBar().showMessage(text, 8000)

    def launch(self, *args):
        try:
            actions.launch(*args)
        except OSError:
            self.message("Could not start " + args[0] + ".")

    def canvas(self, title, subtitle):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("surface")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(14)
        scroll.setWidget(content)
        self.stack.addWidget(scroll)
        head = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(5)
        text.addWidget(label(title, "title"))
        text.addWidget(label(subtitle, "muted", True))
        head.addLayout(text, 1)
        layout.addLayout(head)
        return layout, head

    def tile(self, glyph, title, description, callback, tone=0, key=""):
        b = button("", callback, "tool")
        b.setAccessibleName(title)
        b.setAccessibleDescription(description)
        b.setMinimumHeight(90)
        row = QHBoxLayout(b)
        row.setContentsMargins(15, 10, 15, 10)
        row.setSpacing(12)
        badge = label("")
        badge.setPixmap(icon(glyph, self.colors[tone], True).pixmap(39, 39))
        row.addWidget(badge)
        group = QVBoxLayout()
        group.setSpacing(4)
        group.setAlignment(Qt.AlignVCenter)
        line = QHBoxLayout()
        line.addWidget(label(title, "section"), 1)
        if key:
            line.addWidget(label(key, "key"))
        group.addLayout(line)
        group.addWidget(label(description, "muted", True))
        row.addLayout(group, 1)
        for item in b.findChildren(QLabel):
            item.setAttribute(Qt.WA_TransparentForMouseEvents)
        return b

    def desktop(self):
        page, head = self.canvas("Desktop tools", "Quick actions for your Fedora workspace")
        search = QLineEdit()
        search.setAccessibleName("Search desktop tools")
        search.setPlaceholderText("Find a tool…")
        search.setClearButtonEnabled(True)
        search.setFixedWidth(190)
        head.addWidget(search)
        page.addSpacing(2)
        targets = [
            ("tiles", "Window layouts", "Edit snap zones on each screen.", lambda: self.overlay(actions.tiles), 0, "Meta + T"),
            ("search", "Quick launcher", "Find apps and files with KRunner.", lambda: self.launch("krunner"), 2, "Alt + Space"),
            ("clipboard", "Clipboard", "Choose a recent clipboard item.", lambda: self.overlay(actions.clipboard), 1, "Meta + V"),
            ("rename", "Batch rename", "Preview file name changes in KRename.", lambda: self.launch("krename"), 3),
            ("color", "Color picker", "Pick a pixel and copy its hex code.", lambda: self.overlay(actions.color), 2),
            ("text", "Text extractor", "Select a region to copy English text.", lambda: self.overlay(actions.extract), 0),
            ("screen", "Screen capture", "Take a screenshot or record video.", lambda: self.launch("spectacle", "-l"), 1),
            ("keys", "Shortcuts", "Change KDE and app key bindings.", lambda: self.launch("systemsettings", "kcm_keys"), 3),
            ("share", "Deskflow", "Share a keyboard and mouse across PCs.", lambda: self.launch("deskflow"), 0),
            ("folder", "My PC", "Browse drives and folders in columns.", lambda: self.launch("gio", "launch", str(Path.home() / ".local/share/applications/dolphin-mypc.desktop")), 1),
        ]
        grid = QGridLayout()
        grid.setSpacing(12)
        for col in (0, 1):
            grid.setColumnStretch(col, 1)
        self.tools = [self.tile(*values) for values in targets]
        aliases = ("fancyzones tiling", "powertoys run", "history", "powerrename",
                   "colour", "ocr", "spectacle", "keyboard", "mouse without borders", "dolphin")
        page.addLayout(grid)
        empty = label("No tools found. Try “color” or “files”.", "muted")
        page.addWidget(empty)

        def filter_tools(value):
            shown = 0
            for item, alias in zip(self.tools, aliases):
                grid.removeWidget(item)
                match = value.strip().casefold() in (item.accessibleName()+" "+item.accessibleDescription()+" "+alias).casefold()
                item.setVisible(match)
                if match:
                    grid.addWidget(item, shown // 2, shown % 2)
                    shown += 1
            empty.setVisible(not shown)

        search.textChanged.connect(filter_tools)
        search.returnPressed.connect(lambda: next((t.click() for t in self.tools if t.isVisible()), None))
        filter_tools("")
        awake = section(page, True)
        sun = label("")
        sun.setPixmap(icon("sun", self.colors[3], True).pixmap(39, 39))
        awake.addWidget(sun)
        info = QVBoxLayout()
        info.addWidget(label("Keep awake", "section"))
        self.awake_label = label("Pause automatic sleep for one hour.", "muted", True)
        info.addWidget(self.awake_label)
        awake.addLayout(info, 1)
        self.awake_btn = button("Start 1 hour", lambda: self.set_awake(self.awake.cookie is None))
        awake.addWidget(self.awake_btn)
        page.addStretch()

    def set_awake(self, enable):
        try:
            self.awake.set(enable)
        except dbus.DBusException:
            self.message("Power management is unavailable.")
            return
        self.awake_btn.setText("Stop" if enable else "Start 1 hour")
        if enable:
            from datetime import datetime, timedelta
            end = datetime.now() + timedelta(hours=1)
            self.awake_label.setText("Automatic sleep paused until " + end.strftime("%H:%M"))
            self.sleep_timer.start(3600000)
        else:
            self.awake_label.setText("Pause automatic sleep for one hour.")
            self.sleep_timer.stop()

    def overlay(self, function):
        self.hide()

        def done(value):
            if function in (actions.clipboard, actions.tiles):
                return
            self.open_page(0)
            if value:
                QApplication.clipboard().setText(value)
                self.message("Copied " + value if function is actions.color else "Text copied to clipboard.")
            elif function is actions.extract and value is not None:
                self.message("No text found. Try a larger selection.")

        def failed():
            self.open_page(0)
            self.message("Action unavailable or canceled. Clipboard unchanged.")

        QTimer.singleShot(220, lambda: self.work(function, done, failed))

    def phone_page(self):
        page, head = self.canvas("Phone", "Messages, files and Android screen controls")
        head.addWidget(button("Refresh", self.scan))
        banner = section(page, True)
        banner.setSpacing(18)
        hero = QVBoxLayout()
        hero.setSpacing(10)
        banner.addLayout(hero, 1)
        self.qr = label("")
        self.qr.setAccessibleName("Scan to get KDE Connect from Google Play")
        self.qr.setPixmap(QPixmap(str(actions.ROOT / "android.png")).scaled(135, 135))
        banner.addWidget(self.qr)
        row = QHBoxLayout()
        badge = label("")
        badge.setPixmap(icon("phone", self.colors[1], True).pixmap(48, 48))
        row.addWidget(badge)
        info = QVBoxLayout()
        self.device_title = label("Checking KDE Connect…", "section", True)
        self.device_status = label("", "muted", True)
        info.addWidget(self.device_title)
        info.addWidget(self.device_status)
        row.addLayout(info, 1)
        self.choose = QComboBox()
        self.choose.setAccessibleName("Paired phone")
        self.choose.setMaximumWidth(165)
        self.choose.currentIndexChanged.connect(self.select)
        self.choose.hide()
        row.addWidget(self.choose)
        self.manage = button("Pair phone", self.manage_phone, "primary")
        hero.addLayout(row)
        self.guide = label("Join the same Wi-Fi as your G14. Open KDE Connect on Android, select your phone here and confirm the pairing request.", "muted", True)
        hero.addWidget(self.guide)
        self.download = button("Get KDE Connect for Android", lambda: QDesktopServices.openUrl(QUrl("https://kdeconnect.kde.org/download.html")))
        buttons = QHBoxLayout()
        buttons.addWidget(self.manage)
        buttons.addWidget(self.download)
        buttons.addStretch()
        hero.addLayout(buttons)
        grid = QGridLayout()
        grid.setSpacing(12)
        self.phone_actions = {}
        items = [
            ("messages", "Messages", "Read and reply to SMS.", "sms", 0),
            ("bell", "Notifications", "View recent phone alerts.", "notifications", 3),
            ("send", "Send files", "Choose files to share.", "share", 1),
            ("clipboard", "Send clipboard", "Share current clipboard text.", "clipboard", 2),
            ("ring", "Find phone", "Make your phone ring.", "findmyphone", 3),
            ("phone", "Test connection", "Send a ping to your phone.", "ping", 0),
        ]
        for i, (glyph, title, desc, plugin, tone) in enumerate(items):
            card = self.tile(glyph, title, desc, partial(self.action, plugin), tone)
            card.setEnabled(False)
            self.phone_actions[plugin] = card
            grid.addWidget(card, i // 2, i % 2)
            grid.setColumnStretch(i % 2, 1)
        page.addLayout(grid)
        self.usb = self.tile("mirror", "Mirror Android via USB", "Use scrcpy with one authorized Android phone. Works separately from KDE Connect.", self.start_mirror, 1)
        page.addWidget(self.usb)
        page.addWidget(label("Phone controls light up when the phone connects and its plugins are enabled.", "caption", True))
        page.addStretch()

    def refresh(self):
        if self.pending:
            return
        self.pending = True
        self.work(partial(with_bus, read_phones), self.update_phones, lambda: self.update_phones(None))

    def scan(self):
        self.message("Looking for nearby devices…")
        self.work(lambda: actions.call("org.kde.kdeconnect", "/modules/kdeconnect", "org.kde.kdeconnect.daemon",
                                       "forceOnNetworkChange"), lambda _: QTimer.singleShot(1200, self.refresh),
                  lambda: self.message("Open KDE Connect to check device discovery."))

    def update_phones(self, phones):
        self.pending = False
        self.phones = phones or []
        selected = self.device.id if self.device else None
        self.choose.blockSignals(True)
        self.choose.clear()
        for device in self.phones:
            self.choose.addItem(device.name)
        index = next((i for i, d in enumerate(self.phones) if d.id == selected), 0)
        self.choose.setCurrentIndex(index)
        self.choose.blockSignals(False)
        self.choose.setVisible(len(self.phones) > 1)
        self.select(index, phones is None)

    def select(self, index, unavailable=False):
        device = self.phones[index] if 0 <= index < len(self.phones) else None
        self.device = device
        title = "KDE Connect unavailable" if unavailable else "No phone paired"
        status = "Open KDE Connect to retry." if unavailable else "Scan the code to install KDE Connect from Google Play."
        if device:
            title, status = device.name, device.status()
        self.connection.setText(title)
        self.detail.setText(status if device or unavailable else "Open Phone to pair")
        self.device_title.setText(title)
        self.device_status.setText(status)
        self.manage.setText("KDE Connect" if device or unavailable else "Pair phone")
        self.guide.setVisible(not device)
        self.download.setVisible(not device)
        self.qr.setVisible(not device)
        for name, b in self.phone_actions.items():
            enabled = bool(device and device.supports(name))
            b.setEnabled(enabled)
            b.setToolTip("" if enabled else "Connect your phone and enable this plugin in KDE Connect.")
        tooltip = "G14 Hub · " + escape(title) + (" · " + status if device else "")
        if self.tray.toolTip() != tooltip:
            self.tray.setToolTip(tooltip)
            self.tray.setIcon(self.phone_icon(device))

    def phone_icon(self, device):
        if not device or not device.online:
            return self.windowIcon()
        if device.charge is None:
            return icon("phone", "#55d9b1")
        image = QPixmap(96, 96)
        image.fill(Qt.transparent)
        with QPainter(image) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setBrush(QColor("#65e3c1" if device.charge > 15 else "#ffad77"))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(0, 10, 96, 76, 14, 14)
            painter.setPen(QColor("#102039"))
            font = QFont("Noto Sans")
            font.setBold(True)
            font.setPixelSize(46 if device.charge == 100 else 62)
            painter.setFont(font)
            painter.drawText(image.rect(), Qt.AlignCenter, str(device.charge))
        return QIcon(image)

    def manage_phone(self):
        self.launch("kdeconnect-app", *(["--device", self.device.id] if self.device else []))

    def action(self, plugin):
        phone = self.device
        if not phone or not phone.supports(plugin):
            return
        fail = lambda: self.message("Phone unavailable. Check KDE Connect and phone permissions.")
        if plugin == "sms":
            self.launch("kdeconnect-sms", "--device", phone.id)
            return
        if plugin == "notifications":
            self.work(partial(with_bus, notifications, phone.id),
                      lambda text: self.show_alerts(phone, text), fail)
            return
        if plugin == "share":
            files, _ = QFileDialog.getOpenFileNames(self, "Send files to " + phone.name)
            if not files:
                return
            verb = f"Send {len(files)} file(s) to"
            args = ["--share", *files]
        else:
            args = [{"clipboard": "--send-clipboard", "findmyphone": "--ring", "ping": "--ping"}[plugin]]
        if plugin != "ping":
            if plugin != "share":
                verb = "Ring" if plugin == "findmyphone" else "Send current clipboard to"
            if QMessageBox.question(self, "Confirm", f"{verb} {escape(phone.name)}?",
                                    QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
                return
        self.work(partial(actions.phone_command, phone.id, *args),
                  lambda _: self.message("Request sent to KDE Connect."), fail)

    def show_alerts(self, phone, text):
        if not self.isVisible() or self.stack.currentIndex() != 1 or not self.device or phone.id != self.device.id:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Notifications · " + phone.name)
        dialog.resize(470, 460)
        layout = QVBoxLayout(dialog)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(text)
        layout.addWidget(view)
        layout.addWidget(button("Close", dialog.accept))
        dialog.exec()

    def start_mirror(self):
        if self.mirror_process and self.mirror_process.poll() is None:
            self.message("Android mirror already running.")
            return
        if QMessageBox.question(self, "Mirror Android via USB",
                "Connect one phone by USB. USB debugging gives this computer control of the phone. "
                "Only accept the prompt on your own trusted computer. Turn debugging off when finished.\n\n"
                "Start scrcpy now?", QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
            return
        try:
            self.mirror_process = actions.mirror()
        except OSError:
            self.message("Could not start scrcpy.")
            return
        self.message("Starting USB mirror…")
        QTimer.singleShot(4000, self.check_mirror)

    def check_mirror(self):
        if self.mirror_process.poll() not in (None, 0):
            self.message("No authorized USB phone found. Check the cable and approval prompt.")


class Launcher(QObject):
    @Slot()
    def present(self):
        self.parent().open_page(0)

    @Slot()
    def phone(self):
        self.parent().open_page(1)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("G14 Hub")
    app.setDesktopFileName("g14-hub")
    app.setWindowIcon(QIcon(str(actions.ROOT / "hub.svg")))
    app.setQuitOnLastWindowClosed(False)
    bus = QDBusConnection.sessionBus()
    if not bus.registerService(APP_ID):
        if "--tray" not in sys.argv:
            bus.call(QDBusMessage.createMethodCall(APP_ID, "/Hub", APP_ID, "phone" if "--phone" in sys.argv else "present"))
        return 0
    window = Hub()
    launcher = Launcher(window)
    bus.registerObject("/Hub", APP_ID, launcher, QDBusConnection.ExportAllSlots)
    if "--tray" not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        window.open_page(int("--phone" in sys.argv))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
