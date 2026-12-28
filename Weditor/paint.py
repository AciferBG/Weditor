"""Searchmap und Heightmap auf der Karte zeigen und bemalen."""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap

import height
import light
from lang import tr
from model import Model
from search import CH, CW, PALETTE, SearchMap
from wed import MapPoly

BRUSH, POLY, FILL, SELECT = 'pinsel', 'polygon', 'füllen', 'wählen'
YELLOW = QColor('#ffe000')
MAX = 25


def tint(o):
    """Farbe einer Höhe: orange nach oben, blau nach unten, 0 bleibt durchsichtig."""
    return (*((255, 140, 0) if o > 0 else (50, 120, 255)), round(255 * (.3 + .1 * abs(o)))) if o else (150, 150, 150, 0)


K, B, M = Qt.Key, Qt.MouseButton, Qt.KeyboardModifier


class Paint:
    """Eine Zellenkarte: gemalte Zellen, darüber Polygone, die erst beim Speichern zu Zellen werden."""
    light, max = False, MAX

    def __init__(self, cv, kind=SearchMap):
        self.cv, self.map, self.kind = cv, None, kind
        self.high = kind is height.HeightMap
        self.lut = np.array([tint(o) for o in height.OFFSET] if self.high else [(*c, 255) for c in PALETTE], np.uint8)
        self.choices = height.CHOICES if self.high else list(range(16))
        self.stamp, self.more = None, []        # Zeitstempel der Datei, gleichnamige Dateien an anderer Stelle
        self.on, self.show = False, False       # Malen aktiv, Searchmap sichtbar
        self.tool, self.color, self.size, self.alpha = BRUSH, height.ZERO if self.high else 0, 1, .5
        self.load(None)

    def load(self, m):
        self.map, self.last, self.busy = m, None, False
        self.shapes = Model((), self.cv.walls.size, MapPoly, lambda: self.record('p'))
        self.past, self.future, self.masks = [], [], {}
        if m:
            m.log = lambda: self.record('z')
        self.touch()

    def touch(self):
        """Zellen haben sich geändert."""
        self.pix = self.seen = None
        self.cv.update()

    @property
    def vector(self):
        """Polygon-Werkzeuge: Die Karte behandelt die Maus dann wie bei den Wallgroups."""
        return self.tool in (POLY, SELECT)

    @property
    def dirty(self):
        return bool(self.map and (self.map.dirty or self.shapes.polys))

    @property
    def cells(self):
        """Die Karte, wie sie gespeichert würde: Zellen und Polygone zusammen."""
        if self.seen is None or self.basis is not self.shapes.polys:
            self.basis, self.pix, old, self.masks = self.shapes.polys, None, self.masks, {}
            self.seen = self.map.a.copy()
            for s in self.basis:
                m = old.get(s.pts)
                self.masks[s.pts] = m = self.map.inside(s.pts) if m is None else m
                self.seen[m & ~self.map.over] = s.flags
        return self.seen

    def offset(self, x, y):
        """Höhe der Figur an einem Kartenpunkt."""
        c = self.map.cell(x, y) if self.map else None
        return height.OFFSET[self.cells[c[1], c[0]]] if c else 0

    # ------------------------------------------------ Rückgängig, für Zellen (z) und Polygone (p) gemeinsam
    def record(self, t):
        self.past.append(t)
        self.future.clear()

    def step(self, fn):
        """Zellen und Polygone in einem Schritt ändern."""
        n = len(self.past)
        self.map.begin()
        self.shapes.begin()
        fn()
        self.map.commit()
        self.shapes.commit()
        if len(self.past) > n + 1:
            self.past[n:] = [''.join(self.past[n:])]
        self.touch()

    def undo(self, back=True):
        a, b = (self.past, self.future) if back else (self.future, self.past)
        if not a:
            return
        t = a.pop()
        if 'z' in t:
            self.map.undo(back)
        if 'p' in t:
            self.shapes.undo(back)
        b.append(t)
        self.touch()
        self.cv.changed.emit()
        self.cv.refresh()

    # ------------------------------------------------ Polygone
    def add_shape(self, pts):
        hit = self.map.inside(pts)
        if not hit.any():
            self.cv.say.emit(tr('Das Polygon ist kleiner als eine Zelle. Dafür eignet sich der Pinsel.'))
            return False

        def fn():
            self.map.over[hit] = False
            self.shapes.add(pts, self.color)
        self.step(fn)
        return True

    def bake(self):
        """Nach dem Speichern: Die Polygone gehen in den Zellen auf."""
        def fn():
            self.map.a = self.cells.copy()
            self.map.over = np.zeros(self.map.a.shape, bool)
            self.shapes.polys = []
            self.shapes.select()
        self.step(fn)

    def fill_all(self, i):
        """Die ganze Karte auf einen Wert setzen."""
        def fn():
            self.map.a[:] = i
            self.map.over[:] = False
            self.shapes.polys = []
            self.shapes.select()
        self.step(fn)
        self.cv.changed.emit()
        self.cv.refresh()

    def set_tool(self, t):
        self.tool, self.last = t, None
        if self.on:
            if self.vector:
                return self.cv.draw_mode(t == POLY)
            self.shapes.select()
            self.cv.drawing, self.cv.draft = False, []
        self.cv.refresh()

    def here(self):
        """Zelle unter der Maus."""
        cv = self.cv
        if cv.mouse is None or not self.map:
            return None
        return self.map.cell((cv.mouse.x() - cv.off.x()) / cv.zoom, (cv.mouse.y() - cv.off.y()) / cv.zoom)

    def cell_free(self, pos):
        """Wie here(), aber auch außerhalb der Karte: für Striche über den Rand."""
        cv = self.cv
        return math.floor((pos.x() - cv.off.x()) / cv.zoom / CW), math.floor((pos.y() - cv.off.y()) / cv.zoom / CH)

    # ------------------------------------------------ Maus und Tasten
    def press(self, e):
        cv, m = self.cv, self.map
        if not m or self.busy:
            return
        c = self.here()
        if e.button() == B.RightButton:
            if c:
                i = int(self.cells[c[1], c[0]])
                self.color = height.pick(i) if self.high else i
                cv.picked.emit()
            return
        if e.button() != B.LeftButton:
            return
        m.track = bool(self.shapes.polys)
        if self.tool == FILL:
            if c:
                m.begin()
                m.flood(*c, self.color, self.cells)
                self.done()
        else:
            m.begin()
            self.busy, now = True, self.cell_free(e.position())
            line = e.modifiers() & M.ShiftModifier and self.last
            m.stroke(self.last if line else now, now, self.size, self.color)
            self.last = now
            self.touch()
        cv.moved.emit()

    def move(self, e):
        if self.busy:
            now = self.cell_free(e.position())
            if now != self.last:
                self.map.stroke(self.last, now, self.size, self.color)
                self.last = now
                self.touch()

    def release(self, e):
        if self.busy and e.button() == B.LeftButton:
            self.busy = False
            self.done()

    def done(self):
        self.map.commit()
        self.touch()
        self.cv.changed.emit()

    def key(self, e):
        if e.key() != K.Key_Escape:
            return False
        if self.busy:
            self.map.cancel()
            self.busy = False
            self.touch()
        self.cv.refresh()
        return True

    # ------------------------------------------------ Anzeige
    def image(self):
        cells = self.cells
        if self.pix is None:
            a = self.lut[cells]
            h, w = a.shape[:2]
            a = np.ascontiguousarray(a)
            self.pix = QPixmap.fromImage(QImage(a.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy())
        return self.pix

    def draw(self, g):
        """Vom Bildschirm aus gerechnet; die Karte liegt schon darunter."""
        cv, m = self.cv, self.map
        if not m or not (self.on or self.show):
            return
        z, W, H = cv.zoom, *cv.m.size
        rows, cols = m.a.shape[:2]
        g.save()
        g.setClipRect(QRectF(cv.off.x(), cv.off.y(), W * z, H * z))
        g.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        g.setOpacity(self.alpha)
        cw, ch = CW * z, CH * z
        g.drawPixmap(QRectF(cv.off.x(), cv.off.y(), cols * cw, rows * ch), self.image(), QRectF(0, 0, cols, rows))
        g.setOpacity(1)
        if self.high and cw >= 24:
            self.draw_numbers(g, cw, ch)
        if self.on and cw >= 14:
            g.setPen(QColor(150, 160, 155, 60))
            for c in range(max(0, int(-cv.off.x() / cw)), min(cols, int((cv.width() - cv.off.x()) / cw) + 1) + 1):
                x = cv.off.x() + c * cw
                g.drawLine(QPointF(x, 0), QPointF(x, cv.height()))
            for r in range(max(0, int(-cv.off.y() / ch)), min(rows, int((cv.height() - cv.off.y()) / ch) + 1) + 1):
                y = cv.off.y() + r * ch
                g.drawLine(QPointF(0, y), QPointF(cv.width(), y))
        g.restore()

    def draw_numbers(self, g, cw, ch):
        """Höhe in Pixeln in jede Zelle schreiben, die nicht auf 0 steht."""
        cv, a = self.cv, self.cells
        f = QFont(cv.font())
        f.setPixelSize(max(9, min(16, int(ch * .7))))
        g.setFont(f)
        g.setPen(QColor(255, 255, 255, 230))
        c0, r0 = max(0, int(-cv.off.x() / cw)), max(0, int(-cv.off.y() / ch))
        part = a[r0:int((cv.height() - cv.off.y()) / ch) + 1, c0:int((cv.width() - cv.off.x()) / cw) + 1]
        off = np.array(height.OFFSET)[part]
        for r, c in np.argwhere(off):
            g.drawText(QRectF(cv.off.x() + (c0 + c) * cw, cv.off.y() + (r0 + r) * ch, cw, ch), Qt.AlignmentFlag.AlignCenter,
                       f'{off[r, c]:+d}')

    def outline(self, dots):
        """Umriss einer Zellmenge auf dem Bildschirm."""
        cv, s, p = self.cv, set(dots), QPainterPath()
        w, h = CW * cv.zoom, CH * cv.zoom
        for c, r in s:
            x, y = cv.off.x() + c * w, cv.off.y() + r * h
            for near, a, b in (((c, r - 1), (x, y), (x + w, y)), ((c, r + 1), (x, y + h), (x + w, y + h)),
                               ((c - 1, r), (x, y), (x, y + h)), ((c + 1, r), (x + w, y), (x + w, y + h))):
                if near not in s:
                    p.moveTo(*a)
                    p.lineTo(*b)
        return p

    def draw_shapes(self, g):
        """Gelbe Umrisse der noch nicht gespeicherten Polygone, in Kartenkoordinaten."""
        if self.map and (self.on or self.show):
            for p in self.shapes.polys:
                on = p.uid in self.shapes.sel
                g.setBrush(Qt.BrushStyle.NoBrush)
                for pen in (self.cv.pen(QColor(0, 0, 0, 160), 5 if on else 4), self.cv.pen(YELLOW, 3 if on else 2)):
                    g.setPen(pen)
                    g.drawPath(self.cv.paths(p)[0])

    def draw_tools(self, g):
        cv = self.cv
        if not self.on or not self.map or cv.pan or cv.in_mini(cv.mouse):
            return
        if self.vector:
            v = cv.draft + ([cv.to_map(cv.mouse)] if cv.mouse is not None and not cv.near_first(cv.mouse) else [])
            if cv.draft and len(v) > 2:         # diese Zellen würde das offene Polygon füllen
                mark = self.map.inside(v)
                g.save()
                g.translate(cv.off)
                g.scale(cv.zoom, cv.zoom)
                g.setOpacity(max(.6, self.alpha))
                for r in np.flatnonzero(mark.any(1)):           # zeilenweise zusammengefasst
                    row = np.flatnonzero(np.diff(np.concatenate(([0], mark[r].astype(np.int8), [0]))))
                    for a, b in zip(row[::2], row[1::2]):
                        g.fillRect(QRectF(a * CW, r * CH, (b - a) * CW, CH), QColor(*map(int, self.lut[self.color][:3])))
                g.restore()
            return
        if cv.mouse is None or cv.space:
            return
        c, r = self.cell_free(cv.mouse)
        n = self.size if self.tool == BRUSH else 1
        path = self.outline([(c + i, r + j) for i, j in self.map.brush(n)])
        g.setBrush(Qt.BrushStyle.NoBrush)
        g.setPen(QPen(QColor(0, 0, 0, 200), 4))
        g.drawPath(path)
        g.setPen(QPen(QColor('#ffb347'), 2))
        g.drawPath(path)


class LightPaint(Paint):
    """Lightmap: volle Farben, weicher Pinsel, Aufhellen und Abdunkeln. Polygone werden gleich zu Zellen."""
    light, max = True, 80

    def __init__(self, cv):
        super().__init__(cv, light.LightMap)
        self.color, self.size, self.soft = (255, 255, 255), 8, .5
        self.mode, self.powers = light.COLOR, {light.COLOR: 1., light.LIGHTEN: .25, light.DARKEN: .25}

    @property
    def power(self):
        return self.powers[self.mode]

    @property
    def cells(self):
        return self.map.a

    def at(self, x, y):
        """Licht an einem Kartenpunkt; ohne Lightmap volles Weiß."""
        c = self.map.cell(x, y) if self.map else None
        return tuple(map(int, self.map.a[c[1], c[0]])) if c else (255, 255, 255)

    def image(self):
        if self.pix is None:
            a = np.ascontiguousarray(self.map.a)
            h, w = a.shape[:2]
            self.pix = QPixmap.fromImage(QImage(a.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy())
        return self.pix

    def change(self, mask, base=None):
        self.map.a = self.map.mix(self.map.a if base is None else base, mask, self.mode, self.color, self.power)

    def add_shape(self, pts):
        hit = self.map.inside(pts)
        if not hit.any():
            self.cv.say.emit(tr('Das Polygon ist kleiner als eine Zelle. Dafür eignet sich der Pinsel.'))
            return False
        self.map.begin()
        self.change(light.blur(hit.astype(np.float32), self.soft * self.size / 2))
        self.done()
        return True

    def bake(self):
        pass

    # ------------------------------------------------ Maus
    def spot(self, pos):
        """Mausposition in Zellen, ganze Zahlen sind Zellmitten. Kleine Pinsel rasten auf der Zelle ein."""
        cv = self.cv
        x, y = (pos.x() - cv.off.x()) / cv.zoom / CW, (pos.y() - cv.off.y()) / cv.zoom / CH
        return (math.floor(x), math.floor(y)) if self.size < 3 else (x - .5, y - .5)

    def pick(self, e):
        """Farbe aufnehmen: aus der Lightmap, mit Alt aus der Area (Durchschnitt der Zelle)."""
        c = self.here()
        if not c:
            return
        col = self.map.a[c[1], c[0]]
        if e.modifiers() & M.AltModifier:
            img = self.cv.img
            part = img[c[1] * CH:(c[1] + 1) * CH, c[0] * CW:(c[0] + 1) * CW] if img is not None else np.zeros((0, 0, 3))
            if not part.size:
                return
            col = np.rint(part.reshape(-1, 3).mean(0))
        self.color = tuple(map(int, col))
        self.mode = light.COLOR
        self.cv.picked.emit()
        self.cv.moved.emit()

    def press(self, e):
        m = self.map
        if not m or self.busy:
            return
        if e.button() == B.RightButton:
            return self.pick(e)
        if e.button() != B.LeftButton:
            return
        if self.tool == FILL:
            c = self.here()
            if c:
                m.begin()
                self.change(m.area(*c).astype(np.float32))
                self.done()
        else:
            m.begin()
            self.busy, now = True, self.spot(e.position())
            line = e.modifiers() & M.ShiftModifier and self.last
            self.mask = m.dab(self.last if line else now, now, self.size, self.soft)
            self.last = now
            self.change(self.mask, m.before[0])
            self.touch()
        self.cv.moved.emit()

    def move(self, e):
        if self.busy:
            now = self.spot(e.position())
            if now != self.last:
                self.mask = np.maximum(self.mask, self.map.dab(self.last, now, self.size, self.soft))
                self.last = now
                self.change(self.mask, self.map.before[0])
                self.touch()

    def draw_tools(self, g):
        cv = self.cv
        if self.vector or self.tool == FILL or not self.on or not self.map or cv.pan or cv.space or cv.mouse is None or cv.in_mini(cv.mouse):
            return self.draw_draft(g) if self.vector and self.on else None
        x, y = self.spot(cv.mouse)
        at = QPointF(cv.off.x() + (x + .5) * CW * cv.zoom, cv.off.y() + (y + .5) * CH * cv.zoom)
        g.setBrush(Qt.BrushStyle.NoBrush)
        for r, style in ((self.size / 2, Qt.PenStyle.SolidLine), (self.size / 2 * (1 - self.soft), Qt.PenStyle.DotLine)):
            if style == Qt.PenStyle.DotLine and (self.soft < .05 or r * CW * cv.zoom < 4):
                continue
            for c, w in ((QColor(0, 0, 0, 200), 3.5), (QColor('#ffb347'), 1.6)):
                g.setPen(QPen(c, w, Qt.PenStyle.SolidLine if w > 2 and style == Qt.PenStyle.SolidLine else style))
                g.drawEllipse(at, r * CW * cv.zoom, r * CH * cv.zoom)

    def draw_draft(self, g):
        cv = self.cv
        v = cv.draft + ([cv.to_map(cv.mouse)] if cv.mouse is not None and not cv.near_first(cv.mouse) else [])
        if not cv.draft or len(v) < 3:
            return
        p = QPainterPath()
        p.moveTo(cv.to_screen(*v[0]))
        for q in v[1:]:
            p.lineTo(cv.to_screen(*q))
        c = {light.COLOR: QColor(*self.color, 130), light.LIGHTEN: QColor(255, 255, 255, 90), light.DARKEN: QColor(0, 0, 0, 120)}
        g.fillPath(p, c[self.mode])
