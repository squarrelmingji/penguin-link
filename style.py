from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "tools": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "phone": "M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2z M10 18h4",
    "tiles": "M3 4h18v16H3z M11 4v16 M11 12h10",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
    "clipboard": "M8 5H4v16h16V5h-4 M9 3h6v5H9z M8 12h8 M8 16h6",
    "rename": "M13 4H3v16h17v-8 M9 15l1-4 9-9 3 3-9 9z M17 4l3 3",
    "color": "M5 15l10-10 4 4-10 10H5z M4 20l1-1 M12 4l8 8 M17 6l3-3q3 0 1 3l-3 2",
    "text": "M3 8V3h5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M8 9V7h8v2 M12 7v10 M10 17h4",
    "screen": "M2 6h6l2-3h4l2 3h6v14H2z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1 M18 18l1 1 M5 19l1-1 M18 6l1-1",
    "keys": "M2 5h20v14H2z M6 9h.3 M10 9h.3 M14 9h.3 M18 9h.3 M6 12h.3 M10 12h.3 M14 12h.3 M18 12h.3 M8 15h8",
    "share": "M2 4h14v10H2z M8 14v4 M5 18h5 M13 10l9 5-4 1 2 5-2 1-2-5-3 3z",
    "messages": "M3 4h18v13H9l-6 5z M7 9h10 M7 13h6",
    "send": "M2 10l20-8-8 20-3-9z M11 13L22 2",
    "bell": "M4 17h16l-2-4V9a6 6 0 1 0-12 0v4z M10 20q2 3 4 0 M12 2v1",
    "ring": "M8 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M5 6q-5 6 0 12 M19 6q5 6 0 12",
    "mirror": "M3 13V4h18v16h-9 M3 20h.3 M3 16q4 0 4 4 M3 12q8 0 8 8",
    "folder": "M3 5h7l2 2h9v13H3z M3 10h18",
}


PATHS.update({
    "desktop": "M4 3h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V5q0-2 2-2z M8 21h8 M12 17v4",
    "next": "M9 6l6 6-6 6",
    "down": "M6 9l6 6 6-6",
    "refresh": "M20 10a8 8 0 1 0 0 5 M20 4v6h-6",
    "play": "M6 4v16l13-8z",
    "stop": "M5 5h14v14H5z",
    "color": "M13 6l5 5 M14 7l4-4q3-1 3 3l-4 4 M14 8L4 18l-1 3 3-1 10-10",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
    "folder": "M3 4h6l2 3h10v12q0 1-1 1H4q-1 0-1-1z M3 10h18",
})
TINTS = {
    "blue": ("#57adff", "#2362de"), "lilac": ("#ad88ff", "#6747dd"),
    "teal": ("#32c5b1", "#078480"), "orange": ("#ffb74c", "#ee692a"),
    "rose": ("#ff8a9d", "#d74172"), "slate": ("#92a2bc", "#536582"),
}


def icon(name, color="#ffffff", tint=None):
    bg, transform, box = "", "", "0 0 24 24"
    if tint:
        top, low = TINTS[tint]
        bg = f'''<defs><linearGradient id="ink" x1="0" x2=".3" y1="0" y2="1">
        <stop stop-color="{top}"/><stop offset="1" stop-color="{low}"/></linearGradient></defs>
        <rect x=".5" y=".5" width="39" height="39" rx="11" fill="url(#ink)"
         stroke="white" stroke-opacity=".15"/>'''
        transform, box = "translate(8 8)", "0 0 40 40"
    fill = color if name in ("play", "stop") else "none"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{bg}<path transform="{transform}" d="{PATHS[name]}" stroke="{color}" stroke-width="1.8" fill="{fill}" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    image = QPixmap(120, 120)
    image.fill(Qt.transparent)
    with QPainter(image) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    return QIcon(image)


def theme(dark):
    if dark:
        bg, card, edge = "#191b21", "#252830", "#373a43"
        ink, muted, hover, accent = "#f6f6fd", "#b1b5c4", "#323644", "#b2bcff"
        track, thumb = "#111318", "#373c48"
    else:
        bg, card, edge = "#f2f3f7", "#ffffff", "#dfe1eb"
        ink, muted, hover, accent = "#1a1c26", "#5c6374", "#eef0fc", "#454aba"
        track, thumb = "#e2e4ed", "#ffffff"
    return ink, muted, f"""
    QWidget {{font-family:'Adwaita Sans';font-size:14px;color:{ink};}}
    QMainWindow, QWidget#surface, QScrollArea, QScrollArea > QWidget > QWidget, QStatusBar {{background:{bg};}}
    QLabel {{background:transparent;}}
    QLabel#brand, QLabel#title, QLabel#heading {{font-family:'Inter Display';font-weight:650;}}
    QLabel#brand {{font-size:21px;}}
    QLabel#title {{font-size:28px;color:white;}}
    QLabel#heading {{font-size:18px;}}
    QLabel#name {{font-size:15px;font-weight:600;}}
    QLabel#muted {{color:{muted};font-size:13px;}}
    QLabel#subtitle {{color:#e5e6ff;font-size:14px;}}
    QLabel#number {{background:{hover};color:{accent};font-weight:700;border-radius:13px;}}
    QFrame#group {{background:{card};border-radius:16px;border:1px solid {edge};}}
    QFrame#tabs {{background:{track};border-radius:13px;}}
    QPushButton,QComboBox,QLineEdit {{background:{card};border:1px solid {edge};border-radius:10px;padding:8px 13px;}}
    QLineEdit {{padding-left:7px;selection-background-color:#5359c9;}}
    QPushButton {{font-weight:600;}}
    QPushButton#row {{border:2px solid transparent;border-radius:11px;padding:0;background:transparent;}}
    QPushButton#nav {{border:1px solid transparent;border-radius:10px;color:{muted};background:transparent;padding:7px 12px;}}
    QPushButton:hover, QPushButton#row:hover, QPushButton#nav:hover, QComboBox:hover {{background:{hover};color:{ink};}}
    QPushButton#nav:checked {{background:{thumb};color:{ink};border:1px solid {edge};}}
    QPushButton#row:pressed {{background:{track};}}
    QPushButton#row QLabel:disabled {{color:{muted};}}
    QLabel#key {{background:{bg};border:1px solid {edge};border-radius:5px;color:{muted};padding:2px 6px;font-size:12px;}}
    QFrame#line {{background:{edge};}}
    QPushButton#primary {{background:#ffffff;color:#202142;padding:8px 17px;border:1px solid #ffffff;}}
    QPushButton#primary:hover {{background:#e6e6fc;}}
    QPushButton#glass {{background:rgba(255,255,255,27);border:1px solid rgba(255,255,255,74);color:white;}}
    QPushButton#glass:hover {{background:rgba(255,255,255,50);}}
    QPushButton#link {{border:none;background:transparent;padding:3px;color:{accent};font-size:13px;}}
    QPushButton#link:hover {{text-decoration:underline;}}
    QPushButton:focus, QPushButton#row:focus, QPushButton#nav:focus, QPushButton#link:focus,
    QLineEdit:focus, QComboBox:focus {{border:2px solid {accent};}}
    QPushButton#primary:focus, QPushButton#glass:focus {{border:2px solid #ffcf88;}}
    QToolTip,QMenu,QComboBox QAbstractItemView,QPlainTextEdit {{background:{card};color:{ink};border:1px solid {edge};padding:5px;}}
    QMenu::item {{padding:7px 15px;}}
    QMenu::item:selected {{background:{hover};}}
    """
