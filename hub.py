#!/usr/bin/python3
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from html import escape
from pathlib import Path

import dbus
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, QSize, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from PySide6.QtGui import QDesktopServices, QIcon, QPainter, QPixmap, QColor, QFont, QShortcut, QKeySequence
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QStackedWidget,
    QSystemTrayIcon, QVBoxLayout, QWidget)

import actions
from codes import CodeAlerts
from connect import has_texts, read_phones, notifications
from style import icon, theme
from landscape import Landscape

APP_ID = "io.github.squarrelmingji.PenguinLink"
SMS_TEXT = "Read and reply to SMS"
NO_TEXTS = "No texts yet. Check KDE Connect's SMS permission on your phone."


def label(text, role="", wrap=False):
    item = QLabel()
    item.setObjectName(role)
    item.setTextFormat(Qt.PlainText)
    item.setText(text)
    item.setWordWrap(wrap)
    return item


def literal(text):
    # Qt guesses format. Tag forces rich text, so escaped names show as typed.
    return f"<span>{escape(text)}</span>"


def button(text, callback, role=""):
    item = QPushButton(text)
    item.setObjectName(role)
    item.setCursor(Qt.PointingHandCursor)
    item.clicked.connect(lambda: callback())
    return item


def group():
    frame = QFrame()
    frame.setObjectName("group")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(5, 5, 5, 5)
    layout.setSpacing(0)
    return frame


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
        self.setWindowTitle("Penguin Link")
        self.resize(986, 702)
        self.setMinimumSize(560, 490)
        self.pool = ThreadPoolExecutor(max_workers=3)
        self.completed.connect(self.finish)
        self.ink, self.muted, css = theme(self.palette().window().color().lightness() < 128)
        self.setStyleSheet(css)
        self.phones = []
        self.device = None
        self.textless = set()
        self.codes = None
        self.pending = False
        self.awake = actions.Awake()
        self.sleep_timer = QTimer(self, singleShot=True)
        self.sleep_timer.timeout.connect(lambda: self.set_awake(False))
        self.mirror_process = None
        shell = QWidget()
        shell.setObjectName("surface")
        self.setCentralWidget(shell)
        body = QVBoxLayout(shell)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        header = QGridLayout()
        header.setContentsMargins(30, 19, 30, 17)
        header.setColumnStretch(0, 1)
        header.setColumnStretch(2, 1)
        body.addLayout(header)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(36, 36))
        brand.addWidget(logo)
        self.wordmark = label("Penguin Link", "brand")
        brand.addWidget(self.wordmark)
        brand.addStretch()
        header.addLayout(brand, 0, 0)
        switch = QFrame()
        switch.setObjectName("tabs")
        nav = QHBoxLayout(switch)
        nav.setContentsMargins(4, 4, 4, 4)
        nav.setSpacing(2)
        self.tabs = QButtonGroup(self)
        for i, (name, caption) in enumerate([("desktop", "Desktop"), ("phone", "Phone")]):
            item = button(" " + caption, partial(self.page, i), "nav")
            item.setCheckable(True)
            item.setIcon(icon(name, self.ink))
            item.setIconSize(QSize(17, 17))
            item.setMinimumWidth(112)
            self.tabs.addButton(item, i)
            nav.addWidget(item)
            QShortcut(QKeySequence(f"Ctrl+{i+1}"), self, partial(self.page, i))
        header.addWidget(switch, 0, 1)
        self.search = QLineEdit()
        self.search.setMinimumWidth(134)
        self.search.setMaximumWidth(210)
        self.search.setPlaceholderText("Search tools")
        self.search.setAccessibleName("Search desktop tools")
        self.search.addAction(icon("search", self.muted), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setToolTip("Search tools (Ctrl+K)")
        self.search.setFixedHeight(38)
        self.refresh_btn = button(" Refresh", self.scan)
        self.refresh_btn.setIcon(icon("refresh", self.ink))
        header.addWidget(self.search, 0, 2, Qt.AlignRight)
        header.addWidget(self.refresh_btn, 0, 2, Qt.AlignRight)
        for keys in ("Ctrl+K", "Ctrl+F"):
            QShortcut(QKeySequence(keys), self, self.focus_search)
        QShortcut(QKeySequence("Escape"), self.search, self.search.clear)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.columns = []
        self.desktop()
        self.phone_page()
        self.page(0)
        shell.setFocusPolicy(Qt.ClickFocus)
        shell.setFocus()
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu(self)
        for text, action in [("Desktop tools", lambda: self.open_page(0)),
                             ("Phone dashboard", lambda: self.open_page(1)),
                             ("KDE Connect", lambda: self.launch("kdeconnect-app"))]:
            self.menu.addAction(text).triggered.connect(action)
        self.menu.addSeparator()
        self.menu.addAction("Quit Penguin Link").triggered.connect(QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.clicked_tray)
        self.tray.setToolTip("Penguin Link")
        self.tray.show()
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start(12000)
        self.refresh()
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def page(self, i):
        self.search.setVisible(i == 0)
        self.refresh_btn.setVisible(i == 1)
        if any(t.hasFocus() for t in self.tabs.buttons()):
            self.tabs.button(i).setFocus()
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

    def focus_search(self):
        self.page(0)
        self.search.setFocus()
        self.search.selectAll()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        inset = max(0, (self.width() - 1210) // 2)
        self.centralWidget().layout().setContentsMargins(inset, 0, inset, 0)
        self.wordmark.setVisible(self.width() >= 710)
        self.device_status.setMaximumWidth(max(262, (self.width() - 90) // 2))
        self.awake_label.setMaximumWidth(self.device_status.maximumWidth())
        self.elide_name()
        for pair in self.columns:
            pair.setDirection(QHBoxLayout.LeftToRight if self.width() >= 866 else QHBoxLayout.TopToBottom)

    def canvas(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("surface")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(30, 3, 30, 24)
        layout.setSpacing(22)
        scroll.setWidget(content)
        self.stack.addWidget(scroll)
        return layout

    def banner(self, page):
        scene = Landscape()
        scene.setMinimumHeight(172)
        page.addWidget(scene)
        layout = QVBoxLayout(scene)
        layout.setContentsMargins(28, 20, 30, 21)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignVCenter)
        return scene, layout

    def row(self, glyph, title, description, callback, tint, key=""):
        item = button("", callback, "row")
        item.setAccessibleName(title)
        item.setAccessibleDescription(description)
        item.setMinimumHeight(70)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(13, 7, 13, 7)
        layout.setSpacing(13)
        badge = label("")
        badge.setPixmap(icon(glyph, tint=tint).pixmap(36, 36))
        layout.addWidget(badge)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.setAlignment(Qt.AlignVCenter)
        text.addWidget(label(title, "name"))
        text.addWidget(label(description, "muted", True))
        layout.addLayout(text, 1)
        if key:
            keys = QHBoxLayout()
            keys.setSpacing(4)
            for keycap in key.split(" + "):
                keys.addWidget(label(keycap, "key"), 0, Qt.AlignVCenter)
            layout.addLayout(keys)
        else:
            arrow = label("")
            arrow.setPixmap(icon("next", self.muted).pixmap(15, 15))
            layout.addWidget(arrow)
        for child in item.findChildren(QLabel):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        return item

    def lists(self, page, sections):
        columns = QHBoxLayout()
        columns.setSpacing(20)
        self.columns.append(columns)
        page.addLayout(columns)
        pairs = []
        for title, rows in sections:
            column = QWidget()
            layout = QVBoxLayout(column)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(10)
            layout.addWidget(label(title, "heading"))
            box = group()
            for item in rows:
                box.layout().addWidget(item)
            layout.addWidget(box)
            layout.addStretch()
            columns.addWidget(column, 1)
            pairs.append((column, rows))
        return pairs

    def desktop(self):
        page = self.canvas()
        self.sky, hero = self.banner(page)
        hero.addWidget(label("Keep awake", "title"))
        self.awake_label = label("Prevent this computer from going to sleep.", "subtitle", True)
        hero.addWidget(self.awake_label)
        hero.addSpacing(12)
        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.duration = button("1 hour", self.pick_duration, "glass")
        self.duration.setIcon(icon("down"))
        self.duration.setLayoutDirection(Qt.RightToLeft)
        self.duration.setMinimumWidth(109)
        self.duration.setAccessibleDescription("Choose how long to prevent sleep")
        self.minutes = 60
        self.awake_btn = button(" Start", lambda: self.set_awake(self.awake.cookie is None), "primary")
        self.awake_btn.setIcon(icon("play", "#222449"))
        self.awake_btn.setAccessibleName("Start Keep awake")
        controls.addWidget(self.duration)
        controls.addWidget(self.awake_btn)
        controls.addStretch()
        hero.addLayout(controls)
        my_pc = Path.home() / ".local/share/applications/dolphin-mypc.desktop"
        files = ("folder", "My PC", "Browse folders and drives in Dolphin", lambda: self.launch("gio", "launch", str(my_pc)), "blue")
        if not my_pc.is_file():
            files = ("folder", "Files", "Browse folders and drives in Dolphin", lambda: self.launch("dolphin"), "blue")
        targets = [
            ("tiles", "Window layouts", "Arrange windows in custom zones", lambda: self.overlay(actions.tiles), "blue", "Meta + T"),
            ("search", "Quick launcher", "Find apps and files with KRunner", lambda: self.launch("krunner"), "lilac", "Alt + Space"),
            ("keys", "Shortcuts", "Customize keyboard shortcuts", lambda: self.launch("systemsettings", "kcm_keys"), "slate"),
            ("share", "Deskflow", "Share your mouse and keyboard across PCs", lambda: self.launch("deskflow"), "teal"),
            files,
            ("screen", "Screen capture", "Take screenshots or record video", lambda: self.launch("spectacle", "-l"), "rose"),
            ("text", "Text extractor", "Copy English text from the screen", lambda: self.overlay(actions.extract), "blue"),
            ("color", "Color picker", "Copy a pixel’s hex code", lambda: self.overlay(actions.color), "lilac"),
            ("clipboard", "Clipboard", "Reuse text and images from history", lambda: self.overlay(actions.clipboard), "teal", "Meta + V"),
            ("rename", "Batch rename", "Preview changes to multiple file names", lambda: self.launch("krename"), "orange"),
        ]
        self.tools = [self.row(*data) for data in targets]
        aliases = ("fancyzones tiling", "powertoys run", "keyboard", "mouse without borders", "dolphin",
                   "spectacle", "ocr", "colour", "history", "powerrename krename")
        pairs = self.lists(page, [("Workspace", self.tools[:5]), ("Capture and files", self.tools[5:])])
        empty = label("No matching tools. Try “color” or “files”.", "muted")
        empty.setAlignment(Qt.AlignCenter)
        empty.hide()
        page.addWidget(empty)
        page.addStretch()

        def filter_tools(value):
            query = value.strip().casefold()
            self.sky.setVisible(query in "keep awake sleep timer")
            for item, alias in zip(self.tools, aliases):
                text = f"{item.accessibleName()} {item.accessibleDescription()} {alias}"
                item.setVisible(query in text.casefold())
            for column, rows in pairs:
                column.setVisible(any(not row.isHidden() for row in rows))
            empty.setVisible(self.sky.isHidden() and all(col.isHidden() for col, _ in pairs))
            self.stack.widget(0).verticalScrollBar().setValue(0)

        def run_match():
            if self.search.text().strip():
                first = next((t for t in self.tools if t.isVisible()), None)
                if first:
                    first.click()
                elif self.sky.isVisible():
                    self.awake_btn.setFocus()

        self.search.textChanged.connect(filter_tools)
        self.search.returnPressed.connect(run_match)

    def pick_duration(self):
        menu = QMenu(self)
        for minutes, title in [(30, "30 minutes"), (60, "1 hour"), (120, "2 hours"), (240, "4 hours")]:
            item = menu.addAction(title)
            item.setData(minutes)
            item.setCheckable(True)
            item.setChecked(self.minutes == minutes)
        picked = menu.exec(self.duration.mapToGlobal(self.duration.rect().bottomLeft()))
        if picked:
            self.minutes = picked.data()
            self.duration.setText(picked.text())
        menu.deleteLater()

    def set_awake(self, enable):
        try:
            self.awake.set(enable)
        except dbus.DBusException:
            self.message("Could not change sleep settings. Check KDE Power Management.")
            return
        self.sky.sunrise = enable
        self.sky.update()
        self.duration.setVisible(not enable)
        self.awake_btn.setText(" Stop" if enable else " Start")
        self.awake_btn.setIcon(icon("stop" if enable else "play", "#222449"))
        self.awake_btn.setAccessibleName(("Stop" if enable else "Start") + " Keep awake")
        if enable:
            from datetime import datetime, timedelta
            end = datetime.now() + timedelta(minutes=self.minutes)
            self.awake_label.setText("Automatic sleep paused until " + end.strftime("%H:%M"))
            self.sleep_timer.start(self.minutes * 60000)
        else:
            self.awake_label.setText("Prevent this computer from going to sleep.")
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
        page = self.canvas()
        self.phone_sky, hero = self.banner(page)
        self.device_title = label("Checking…", "title")
        self.device_status = label("", "subtitle", True)
        hero.addWidget(self.device_title)
        hero.addWidget(self.device_status)
        hero.addSpacing(12)
        line = QHBoxLayout()
        self.choose = QComboBox()
        self.choose.setAccessibleName("Paired phone")
        self.choose.setMaximumWidth(165)
        self.choose.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choose.setMinimumContentsLength(10)
        self.choose.currentIndexChanged.connect(self.select)
        self.choose.hide()
        self.manage = button("Pair phone", self.manage_phone, "primary")
        line.addWidget(self.manage)
        line.addWidget(self.choose)
        line.addStretch()
        hero.addLayout(line)

        self.guide = group()
        page.addWidget(self.guide)
        guide = QHBoxLayout()
        guide.setContentsMargins(22, 16, 22, 16)
        guide.setSpacing(24)
        self.guide.layout().addLayout(guide)
        steps = QVBoxLayout()
        steps.setSpacing(15)
        steps.addWidget(label("Pair with Android", "heading"))
        for number, (title, hint) in enumerate([
            ("Install KDE Connect", "Scan the code on your phone to open Google Play."),
            ("Join the same Wi-Fi", "Connect both devices, then open KDE Connect on Android."),
            ("Confirm the pairing", "Choose your phone in KDE Connect and accept the request on Android."),
        ], 1):
            row = QHBoxLayout()
            row.setSpacing(12)
            index = label(str(number), "number")
            index.setFixedSize(26, 26)
            index.setAlignment(Qt.AlignCenter)
            row.addWidget(index, 0, Qt.AlignTop)
            text = QVBoxLayout()
            text.setSpacing(3)
            text.addWidget(label(title, "name"))
            text.addWidget(label(hint, "muted", True))
            row.addLayout(text, 1)
            steps.addLayout(row)
        guide.addLayout(steps, 1)
        code = QVBoxLayout()
        self.qr = label("")
        self.qr.setAccessibleName("Scan for KDE Connect on Google Play")
        self.qr.setPixmap(QPixmap(str(actions.ROOT / "android.png")).scaled(180, 180))
        code.addWidget(self.qr, 0, Qt.AlignCenter)
        self.download = button("Other download options", lambda: QDesktopServices.openUrl(QUrl("https://kdeconnect.kde.org/download.html")), "link")
        code.addWidget(self.download)
        guide.addLayout(code)
        self.phone_actions = {}
        items = [
            ("messages", "Messages", SMS_TEXT, "sms", "teal"),
            ("bell", "Notifications", "View recent phone alerts", "notifications", "orange"),
            ("ring", "Find phone", "Make your phone ring", "findmyphone", "rose"),
            ("send", "Send files", "Choose files to share", "share", "blue"),
            ("clipboard", "Send clipboard", "Share copied text, image or file", "clipboard", "lilac"),
            ("phone", "Test connection", "Send a ping to your phone", "ping", "slate"),
        ]
        for glyph, title, desc, plugin, tone in items:
            item = self.row(glyph, title, desc, partial(self.action, plugin), tone)
            item.setEnabled(False)
            self.phone_actions[plugin] = item
        rows = list(self.phone_actions.values())
        self.phone_groups = self.lists(page, [("Phone activity", rows[:3]), ("Sharing and connection", rows[3:])])
        for column, _ in self.phone_groups:
            column.hide()
        box = group()
        self.usb = self.row("mirror", "Mirror Android via USB", "Control an authorized phone with scrcpy. No Wi-Fi pairing needed.", self.start_mirror, "lilac")
        box.layout().addWidget(self.usb)
        page.addWidget(box)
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
        if self.codes:
            self.codes.watch(self.phones)
        selected = self.device.id if self.device else None
        self.choose.blockSignals(True)
        names = [device.name for device in self.phones]
        if names != [self.choose.itemText(i) for i in range(self.choose.count())]:
            self.choose.clear()
            self.choose.addItems(names)
        index = next((i for i, d in enumerate(self.phones) if d.id == selected), 0)
        self.choose.setCurrentIndex(index)
        self.choose.blockSignals(False)
        self.choose.setVisible(len(self.phones) > 1)
        self.select(index, phones is None)

    def elide_name(self):
        title = self.device.name if self.device else self.device_title.toolTip()
        if title:
            width = min(550, int((self.width()-70)*.53))
            self.device_title.setText(self.device_title.fontMetrics().elidedText(title, Qt.ElideRight, width))

    def select(self, index, unavailable=False):
        device = self.phones[index] if 0 <= index < len(self.phones) else None
        self.device = device
        title = "KDE Connect unavailable" if unavailable else "Connect your phone"
        status = "Open KDE Connect, then refresh this page." if unavailable else "Share files and read messages."
        if device:
            title = device.name
            status = device.status() if device.online else "Offline. Open KDE Connect on both devices and check Wi-Fi."
        self.device_title.setToolTip(literal(title) if device else title)
        self.elide_name()
        self.device_status.setText(status)
        self.manage.setText("Open KDE Connect" if device or unavailable else "Pair phone")
        self.guide.setVisible(not device)
        self.phone_sky.sunrise = bool(device and device.online)
        self.phone_sky.update()
        for column, _ in self.phone_groups:
            column.setVisible(bool(device and device.online))
        self.tabs.button(1).setToolTip(literal(f"{title}  {status}") if device else title)
        if device and device.online and device.charge is not None:
            self.tabs.button(1).setText(f" Phone  {device.charge}%")
        else:
            self.tabs.button(1).setText(" Phone")
        for name, b in self.phone_actions.items():
            enabled = bool(device and device.supports(name))
            b.setEnabled(enabled)
            b.setToolTip("" if enabled else "Connect your phone and enable this plugin in KDE Connect.")
        sms = self.phone_actions["sms"]
        text = NO_TEXTS if device and device.id in self.textless else SMS_TEXT
        sms.findChild(QLabel, "muted").setText(text)
        sms.setAccessibleDescription(text)
        tooltip = "Penguin Link · " + title + (" · " + status if device else "")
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
            # KDE Connect SMS requests threads itself. The first ones arrive within seconds.
            QTimer.singleShot(15000, partial(self.check_texts, phone.id))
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
            if QMessageBox.question(self, "Confirm", literal(f"{verb} {phone.name}?"),
                                    QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
                return
        if plugin == "clipboard":
            # KDE Connect ignores empty text and empty file lists, then sends older content.
            mime = QApplication.clipboard().mimeData()
            if not mime or not (mime.urls() if mime.hasUrls() else mime.hasImage() or mime.text()):
                self.message("Clipboard is empty or unreadable. Nothing sent.")
                return
        self.work(partial(actions.phone_command, phone.id, *args),
                  lambda _: self.message("Request sent to KDE Connect."), fail)

    def check_texts(self, phone):
        def done(found):
            (self.textless.discard if found else self.textless.add)(phone)
            self.refresh()
        self.work(partial(with_bus, has_texts, phone), done, lambda: None)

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
        dialog.deleteLater()  # Drop notification text now, not at exit.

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
    app.setApplicationName("Penguin Link")
    app.setDesktopFileName("penguin-link")
    app.setWindowIcon(QIcon(str(actions.ROOT / "hub.svg")))
    app.setQuitOnLastWindowClosed(False)
    bus = QDBusConnection.sessionBus()
    if not bus.registerService(APP_ID):
        if "--tray" not in sys.argv:
            bus.call(QDBusMessage.createMethodCall(APP_ID, "/Hub", APP_ID, "phone" if "--phone" in sys.argv else "present"))
        return 0
    window = Hub()
    window.codes = CodeAlerts()
    launcher = Launcher(window)
    bus.registerObject("/Hub", APP_ID, launcher, QDBusConnection.ExportAllSlots)
    if "--tray" not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        window.open_page(int("--phone" in sys.argv))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
