"""Draw the sleep timer's alpine skyline at the current display scale."""
from random import Random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath,
                           QPixmap, QPolygonF, QRadialGradient)
from PySide6.QtWidgets import QWidget


class Landscape(QWidget):
    sunrise = False
    cache_key = None

    def paintEvent(self, event):
        scale = self.devicePixelRatioF()
        key = (self.size(), scale, self.sunrise)
        if self.cache_key != key:
            self.scene = QPixmap(self.size() * scale)
            self.scene.setDevicePixelRatio(scale)
            self.scene.fill(Qt.transparent)
            with QPainter(self.scene) as painter:
                draw_scene(painter, self.rect(), self.sunrise)
            self.cache_key = key
        with QPainter(self) as painter:
            painter.drawPixmap(0, 0, self.scene)


def draw_scene(p, rect, dawn):
    rng = Random(14)
    p.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(rect), 19, 19)
    p.setClipPath(clip)
    p.setPen(Qt.NoPen)
    # Anchor the moon to the right. Keep it round at any window width.
    center = max(rect.width() * .733, min(470, rect.width() * .81))
    p.translate(center, 0)
    p.scale(rect.height() / 180, rect.height() / 180)
    sky = QRadialGradient(0, 128, 435)
    colors = (("#fff1bf", "#ffa276", "#ad627b", "#51375f", "#302744") if dawn else
              ("#ffd6c6", "#ae99da", "#6467bc", "#343975", "#191e49"))
    for stop, color in zip((0, .17, .39, .72, 1), colors):
        sky.setColorAt(stop, QColor(color))
    p.fillRect(-4000, 0, 8000, 180, sky)
    if not dawn:
        for _ in range(165):
            x, y = rng.uniform(-660, 360), rng.uniform(0, 108)
            r = rng.choice([.38, .5, .6, .8, 1.1])
            p.setBrush(QColor(242, 241, 255, rng.randint(85, 220)))
            p.drawEllipse(QPointF(x, y), r, r)
        for x, y in [(-216, 55), (97, 25), (-367, 21), (-89, 32), (41, 80)]:
            p.setBrush(QColor("#fff3db"))
            p.drawEllipse(QPointF(x, y), .6, 3.2)
            p.drawEllipse(QPointF(x, y), 2.6, .6)
    y = 84 if dawn else 55
    halo = QRadialGradient(0, y, 68)
    halo.setColorAt(0, QColor(255, 244, 204, 155 if dawn else 95))
    halo.setColorAt(1, QColor(255, 227, 211, 0))
    p.setBrush(halo)
    p.drawEllipse(QPointF(0, y), 68, 68)
    moon = QPainterPath()
    moon.addEllipse(QPointF(0, y), 26, 26)
    if not dawn:
        cut = QPainterPath()
        cut.addEllipse(QPointF(10, y - 8), 22, 22)
        moon = moon.subtracted(cut)
    p.setBrush(QColor("#fffae2"))
    p.drawPath(moon)

    def shape(points, color):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))

    def ridge(points, color, rough=2):
        edge = []
        for (x, a), (end, b) in zip(points, points[1:]):
            for i in range(x, end, 3):
                edge.append((i, a + (b-a)*(i-x)/(end-x) + rng.uniform(-rough, rough)))
        shape([(-4000, 190), (-4000, points[0][1]), *edge,
               (4000, points[-1][1]), (4000, 190)], color)

    ridge([(-560, 61), (-282, 85), (-213, 58), (-188, 74), (-158, 69), (-87, 109),
           (-45, 96), (-16, 108), (27, 85), (38, 89), (123, 56), (389, 42)],
          "#b96068" if dawn else "#776db7")
    ridge([(-540, 77), (-322, 89), (-289, 81), (-245, 103), (-196, 94), (-146, 64),
           (-136, 68), (-105, 47), (-74, 79), (-66, 77), (-25, 113), (7, 121),
           (54, 94), (106, 79), (149, 41), (182, 73), (246, 46), (410, 69)],
          "#813d5b" if dawn else "#484791")
    light = "#f9ae85" if dawn else "#beb1ed"
    shape([(-106, 46), (-73, 79), (-66, 77), (-33, 107), (-69, 88), (-84, 75),
           (-81, 83), (-102, 64), (-97, 73), (-109, 59), (-124, 64)], light)
    shape([(149, 40), (139, 61), (127, 67), (129, 72), (85, 94), (112, 74)], light)
    ridge([(-475, 46), (-389, 73), (-334, 67), (-251, 107), (-217, 93), (-125, 116),
           (-82, 106), (-15, 130), (39, 124), (122, 86), (174, 97), (322, 57)],
          "#583051" if dawn else "#303574", 1.4)
    lake = QLinearGradient(0, 128, 0, 180)
    lake.setColorAt(0, QColor("#ffbe90" if dawn else "#c6b8ed"))
    lake.setColorAt(1, QColor("#813d5b" if dawn else "#4858aa"))
    p.fillRect(-4000, 128, 8000, 60, lake)
    for i in range(90):
        x, y = rng.gauss(0, 52), rng.uniform(128, 180)
        p.fillRect(QRectF(x, y, rng.uniform(2, 27), rng.uniform(.4, 1.3)),
                   QColor(255, 236, 212, 172 if abs(x) < 13 else 60))
    for side in (-1, 1):
        p.save()
        p.scale(side, 1)
        for start, slope, color, size in [(24, .32, "#232958", .44), (86, .25, "#151d43", 1)]:
            base = 121 + start * .51
            shape([(start, base), (500, base - (500-start) * slope), (4000, 22),
                   (4000, 200), (start+196, base+18), (start+69, base+6)], color)
            for x in range(start+5, 450, 3 if size < 1 else 5):
                y = base - slope * (x-start) + rng.uniform(-2, 3)
                h = size * rng.uniform(.25, 1) * min(125, .59*(x-start))
                branches = [(.0, 1), (.09, .61), (.04, .65), (.15, .32), (.07, .4), (.19, .04)]
                pine = [(x+dx*h, y-dy*h) for dx, dy in branches]
                shape([(x, y+6), *reversed(pine), *((2*x-a, b) for a, b in pine)], color)
        p.restore()
    shade = QLinearGradient(0, 0, rect.width(), 0)
    shade.setColorAt(0, QColor("#191b3d"))
    narrow = rect.width() < 650
    shade.setColorAt(.50 if narrow else .32, QColor(26, 26, 64, 217))
    shade.setColorAt(.76 if narrow else .64, QColor(25, 26, 64, 0))
    p.resetTransform()
    p.fillRect(rect, shade)
