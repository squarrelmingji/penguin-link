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


def icon(name, color="#84ccff", tile=False):
    bg = '<rect width="40" height="40" rx="11" fill="'+color+'" fill-opacity=".13"/>' if tile else ""
    box = "0 0 40 40" if tile else "0 0 24 24"
    transform = "translate(8 8)" if tile else ""
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{bg}<path transform="{transform}" d="{PATHS[name]}" stroke="{color}" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    image = QPixmap(96, 96)
    image.fill(Qt.transparent)
    with QPainter(image) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    return QIcon(image)


def theme(dark):
    if dark:
        bg, card, edge, ink, muted, hover = "#171e29", "#222c3a", "#344154", "#edf4fc", "#afc0d4", "#2b394d"
        colors = ["#74bdff", "#54dbc3", "#bba6ff", "#ffbd73"]
    else:
        bg, card, edge, ink, muted, hover = "#f3f6fa", "#ffffff", "#dce3ed", "#182638", "#53657b", "#eaf2ff"
        colors = ["#1768bb", "#007a6c", "#7251bd", "#b45312"]
    return colors, f"""
    QWidget {{font-size: 14px; color:{ink};}}
    QMainWindow, QWidget#surface, QScrollArea, QScrollArea > QWidget > QWidget {{background:{bg};}}
    QLabel {{background:transparent;}}
    QLabel#title {{font-size:27px;font-weight:700;}}
    QLabel#section {{font-size:16px;font-weight:650;}}
    QLabel#muted {{color:{muted};font-size:13px;}}
    QLabel#caption {{color:{muted};font-size:12px;}}
    QFrame#rail {{background:#102039; border:0;}}
    QFrame#rail QLabel {{color:#f6faff;}}
    QFrame#rail QLabel#caption {{color:#a1bad6;}}
    QFrame#rail QLabel#brand {{font-size:20px;font-weight:700;}}
    QPushButton#nav {{text-align:left;padding:13px 15px;background:transparent;border:0;color:#d4e5fa;font-weight:600;}}
    QPushButton#nav:hover {{background:#1b3555;}}
    QPushButton#nav:checked {{background:#244773;color:white;}}
    QFrame#card,QPushButton#tool {{background:{card};border:1px solid {edge};border-radius:13px;}}
    QPushButton, QLineEdit, QComboBox, QPlainTextEdit {{background:{card};border:1px solid {edge};border-radius:8px;padding:8px 12px;}}
    QPushButton {{font-weight:550;}}
    QPushButton#tool:hover,QPushButton:hover {{background:{hover};border-color:{colors[0]};}}
    QPushButton#tool:pressed,QPushButton:pressed {{background:{edge};}}
    QPushButton#primary {{background:#1767be; color:white;border:1px solid #1767be;}}
    QPushButton#primary:hover {{background:#19569c;}}
    QPushButton:focus,QPushButton#nav:focus,QPushButton#tool:focus,QLineEdit:focus,QComboBox:focus {{border:2px solid {colors[0]};}}
    QPushButton#tool:disabled {{background:{bg};border-color:{edge};}}
    QPushButton#tool QLabel:disabled {{color:{muted};}}
    QLabel#key {{background:{bg};border:1px solid {edge};border-radius:5px;color:{muted};padding:3px 6px;font-size:11px;}}
    QToolTip,QMenu,QComboBox QAbstractItemView {{background:{card};color:{ink};border:1px solid {edge};padding:5px;}}
    QMenu::item:selected {{background:{hover};}}
    """
