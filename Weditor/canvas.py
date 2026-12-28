"""Die Karte: Zoomen, Verschieben, Zeichnen, Greifen."""
import math

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QLineEdit, QApplication, QWidget

import figure
from model import Model
from height import HeightMap
from lang import tr
from overlay import TILE, missed
from paint import YELLOW, LightPaint, Paint
from wed import SEMI, MapPoly, inside

GREEN, BRIGHT, RED = QColor('#00e640'), QColor('#7dff9b'), QColor('#ff2a2a')
GRAB, EDGE = 10, 7              # Trefferzonen in Bildschirmpunkten, bei jedem Zoom gleich
ZMIN, ZMAX = .05, 64
K, B, M = Qt.Key, Qt.MouseButton, Qt.KeyboardModifier
ARROWS = {K.Key_Left: (-1, 0), K.Key_Right: (1, 0), K.Key_Up: (0, -1), K.Key_Down: (0, 1)}


def dist(ax, ay, bx, by, x, y):
    """Abstand von (x, y) zur Strecke a-b."""
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / n)) if n else 0
    return math.hypot(ax + t * dx - x, ay + t * dy - y)


class Canvas(QWidget):
    changed = Signal()              # Polygone geändert
    picked = Signal()               # Auswahl geändert
    moved = Signal()                # Maus oder Zoom, für die Statuszeile
    mode = Signal(bool)             # Zeichnen an oder aus
    menu = Signal(object, object)   # Bildschirmposition, Kartenpunkt
    say = Signal(str)
    leave = Signal()                # Esc in der Vorschau
    closed = Signal()               # neues Polygon auf Searchmap oder Heightmap, die Farbe fehlt noch

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.walls, self.levels = Model(), []
        self.zoom, self.off = 1.0, QPointF(0, 0)        # Bildschirm = Karte * zoom + off
        self.drawing, self.draft = False, []
        self.show_polys, self.show_numbers, self.show_figure, self.hidden = True, True, False, set()
        self.mouse, self.over = None, False
        self.space, self.pan, self.drag = False, None, None
        self.hot = None                                 # ('punkt', uid, n), ('kante', uid, n) oder ('fläche', uid)
        self.fit_later = True
        self.cache = {}
        self.search, self.height_, self.light = Paint(self), Paint(self, HeightMap), LightPaint(self)
        self.maps = (self.search, self.height_, self.light)
        self.img, self.clean, self.shine = None, False, True      # clean: Vorschau ohne alle Hilfslinien; shine: Figur beleuchten
        self.sprite, self.tick, self.lit = figure.load(), 0, {}
        self.clock = QTimer(self, interval=66)                    # das Spiel zeigt 15 Bilder in der Sekunde
        self.clock.timeout.connect(self.animate)
        self.paint = self.search            # die Karte, die gerade bemalt wird
        self.show_tiles, self.show_missed, self.gaps = False, False, {}
        self.show_mini, self.mini_drag, self.white = True, False, set()     # white: weiß gefüllte Wandpolygone, nur Anzeige

    @property
    def m(self):
        """Die Polygone, die Maus und Tasten gerade bearbeiten."""
        p = self.paint
        return p.shapes if p.on and p.vector else self.walls

    @property
    def raster(self):
        """Pinsel oder Füllen ist aktiv."""
        return self.paint.on and not self.paint.vector

    # ------------------------------------------------ Karte
    def load(self, img, model):
        """img: Array H x B x 3 oder None."""
        self.walls, self.levels, self.cache = model, [], {}
        self.hidden.clear()
        self.white.clear()
        self.gaps = {}
        self.img = img
        for p in self.maps:
            p.load(None)
        self.drawing, self.draft, self.drag, self.pan, self.hot = False, [], None, None, None
        self.mode.emit(False)
        if img is not None:
            h, w = img.shape[:2]
            q = QImage(img.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
            self.levels = [QPixmap.fromImage(q)]
            while min(q.width(), q.height()) > 300 and len(self.levels) < 5:
                q = q.scaled(max(1, q.width() // 2), max(1, q.height() // 2), Qt.AspectRatioMode.IgnoreAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
                self.levels.append(QPixmap.fromImage(q))
        self.fit()

    def fit(self):
        W, H = self.m.size
        if not W or self.width() < 50:
            self.fit_later = True
            return
        self.fit_later = False
        self.zoom = max(ZMIN, min(4, .98 * min(self.width() / W, self.height() / H)))
        self.off = QPointF((self.width() - W * self.zoom) / 2, (self.height() - H * self.zoom) / 2)
        self.refresh()

    def resizeEvent(self, e):
        if self.fit_later:
            self.fit()

    def zoom_at(self, z, pos=None):
        """Auf z zoomen; der Kartenpunkt unter pos bleibt stehen."""
        pos = pos or QPointF(self.width() / 2, self.height() / 2)
        z = max(ZMIN, min(ZMAX, z))
        self.off = pos - (pos - self.off) * (z / self.zoom)
        self.zoom = z
        self.keep()
        self.refresh()

    def keep(self):
        """Die Karte nie ganz aus dem Fenster schieben."""
        W, H = self.m.size[0] * self.zoom, self.m.size[1] * self.zoom
        self.off = QPointF(max(80 - W, min(self.width() - 80, self.off.x())), max(80 - H, min(self.height() - 80, self.off.y())))

    def go_to(self, box, near=False):
        """Polygon in die Mitte holen; near: auch heranzoomen."""
        x0, y0, x1, y1 = box
        if near:
            self.zoom = max(ZMIN, min(16, .6 * min(self.width() / (x1 - x0 + 8), self.height() / (y1 - y0 + 8))))
        c = QPointF((x0 + x1) / 2, (y0 + y1) / 2) * self.zoom
        self.off = QPointF(self.width() / 2, self.height() / 2) - c
        self.refresh()

    def visible_box(self, box):
        a, b = self.to_screen(box[0], box[1]), self.to_screen(box[2], box[3])
        return a.x() < self.width() - 20 and b.x() > 20 and a.y() < self.height() - 20 and b.y() > 20

    def to_map(self, p):
        """Bildpunkt unter der Maus, auf der Karte begrenzt."""
        x, y = (p.x() - self.off.x()) / self.zoom, (p.y() - self.off.y()) / self.zoom
        return max(0, min(self.m.size[0], math.floor(x))), max(0, min(self.m.size[1], math.floor(y)))

    def to_screen(self, x, y):
        """Mitte eines Bildpunkts auf dem Bildschirm."""
        return QPointF((x + .5) * self.zoom + self.off.x(), (y + .5) * self.zoom + self.off.y())

    def refresh(self):
        if self.mouse is not None and not self.drag:
            self.hot = self.probe(self.mouse)
        self.shape()
        self.update()
        self.moved.emit()

    # ------------------------------------------------ Treffer
    def shown(self, p):
        return len(p.pts) > 2 and (isinstance(p, MapPoly) or self.show_polys and p.uid not in self.hidden)

    def probe(self, pos, only_area=False):
        """Was liegt unter der Maus? Punkte vor Kanten vor Flächen; Punkte und Kanten nur bei gewählten Polygonen."""
        if self.drawing or self.raster or self.clean or not self.m.size[0] or self.in_mini(pos):
            return None
        x, y = pos.x(), pos.y()
        if not only_area:
            best, edge = None, None
            for p in self.m.chosen():
                if not self.shown(p):
                    continue
                s = [self.to_screen(*q) for q in p.pts]
                for i, q in enumerate(s):
                    d = math.hypot(q.x() - x, q.y() - y)
                    if d <= GRAB:
                        k = (d - (3 if (p.uid, i) in self.m.pts else 0), ('punkt', p.uid, i))
                        best = min(best, k) if best else k
                a, b = min(q.x() for q in s), max(q.x() for q in s)
                c, d = min(q.y() for q in s), max(q.y() for q in s)
                if max(b - a, d - c) < 40:          # winzig auf dem Schirm: lieber das ganze Polygon greifen
                    continue
                for i in range(len(s)):
                    if p.hover and i == 1:          # zwischen Baseline und Fläche ist keine Kante
                        continue
                    j = (i + 1) % len(s) if not (p.hover and i == len(s) - 1) else 2
                    d = dist(s[i].x(), s[i].y(), s[j].x(), s[j].y(), x, y)
                    if d <= EDGE and (not edge or d < edge[0]):
                        edge = (d, ('kante', p.uid, i))
            if best or edge:
                return (best or edge)[1]
        hits = self.areas(pos)
        chosen = next((u for u in hits if u in self.m.sel), None)
        return ('fläche', chosen or hits[0]) if hits else None

    def areas(self, pos):
        """Alle Polygone unter der Maus, das kleinste zuerst. Auch knapp neben einer Linie zählt."""
        mx, my = (pos.x() - self.off.x()) / self.zoom - .5, (pos.y() - self.off.y()) / self.zoom - .5
        r, out = 5 / self.zoom, []
        for p in self.m.polys:
            if not self.shown(p):
                continue
            x0, y0, x1, y1 = p.box()
            if not (x0 - r <= mx <= x1 + r and y0 - r <= my <= y1 + r):
                continue
            v = p.body
            if inside(v, mx, my) or any(dist(*a, *b, mx, my) <= r for a, b in zip(v, v[1:] + v[:1])) or \
                    p.hover and dist(*p.pts[0], *p.pts[1], mx, my) <= r:
                area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(v, v[1:] + v[:1])))
                out.append((area, p.uid))
        return [u for _, u in sorted(out)]

    # ------------------------------------------------ Zeichnen von Polygonen
    def draw_mode(self, on):
        self.drawing, self.draft = on and bool(self.m.size[0]), []
        if self.drawing:
            self.m.select()
            self.picked.emit()
        self.mode.emit(self.drawing)
        self.refresh()

    def close_draft(self):
        if len(self.draft) < 3:
            return self.say.emit(tr('Ein Polygon braucht mindestens drei Punkte.'))
        pts, self.draft = self.draft, []
        if self.paint.on:
            if self.paint.light:            # wird gleich zu Zellen, das nächste Polygon kann folgen
                if not self.paint.add_shape(pts):
                    self.changed.emit()
            elif self.paint.add_shape(pts):
                self.drawing = False
                self.mode.emit(False)
                self.changed.emit()
                self.closed.emit()
            return self.refresh()
        self.m.begin()
        self.m.add(pts)
        self.m.commit()
        self.drawing = False
        self.show_polys = True
        self.mode.emit(False)
        self.changed.emit()
        self.refresh()

    def near_first(self, pos):
        if len(self.draft) < 3:
            return False
        s = self.to_screen(*self.draft[0])
        return math.hypot(s.x() - pos.x(), s.y() - pos.y()) <= GRAB + 2

    # ------------------------------------------------ Maus
    def mousePressEvent(self, e):
        self.setFocus()
        self.mouse = pos = e.position()
        if not self.m.size[0]:
            return
        if e.button() == B.MiddleButton or e.button() == B.LeftButton and (self.space or self.clean):
            self.pan = (e.button(), pos, QPointF(self.off))
            return self.shape()
        if self.pan or self.drag or self.clean:
            return
        if e.button() == B.LeftButton and self.in_mini(pos):
            self.mini_drag = True
            return self.mini_go(pos)
        if self.raster:
            return self.paint.press(e)
        if e.button() == B.RightButton and self.paint.on and self.paint.light and not self.draft:
            return self.paint.pick(e)
        if e.button() == B.RightButton:
            return self.right(e)
        if e.button() != B.LeftButton:
            return
        if self.drawing:
            if self.near_first(pos):
                return self.close_draft()
            q = self.to_map(pos)
            if not self.draft or q != self.draft[-1]:
                self.draft.append(q)
            self.update()
            return self.moved.emit()
        shift, m = bool(e.modifiers() & M.ShiftModifier), self.m
        self.hot = h = self.probe(pos)
        self.drag = d = {'pos': pos, 'live': False, 'base': None, 'kind': None, 'click': None}
        if h and h[0] == 'punkt':
            k = h[1:]
            if shift:
                m.select(m.sel, m.pts ^ {k})
            elif k not in m.pts:
                m.select(m.sel, {k})
            d['kind'] = 'move' if k in m.pts else None
            if k in m.pts and not shift and len(m.pts) > 1:
                d['click'] = lambda: m.select(m.sel, {k})
        elif h and h[0] == 'kante' and not shift:
            m.begin()
            m.insert(h[1], h[2], self.to_map(pos))
            d.update(kind='move', live=True, base=list(m.polys))
            self.hot = ('punkt', h[1], h[2] + 1)
        elif h and shift:
            hits = self.areas(pos)
            if hits:
                u = next((x for x in hits if x not in m.sel), hits[0])
                m.select([x for x in m.sel if x != u] if u in m.sel else m.sel + [u])
        elif h:
            if h[1] in m.sel:               # ziehen verschiebt, ein bloßer Klick wählt das Polygon darunter
                hits = self.areas(pos)
                d['kind'] = 'move'

                def click(had=bool(m.pts), sel=list(m.sel)):
                    n = hits.index(h[1]) if h[1] in hits else 0
                    m.select([h[1]] if had or len(sel) > 1 else [hits[(n + 1) % len(hits)]])
                d['click'], d['whole'] = click, True
            else:
                m.select([h[1]])
        else:
            d['kind'], d['add'] = 'box', shift
            d['click'] = None if shift else lambda: m.select()
        self.picked.emit()
        self.shape()
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.drawing and self.draft and e.button() == B.LeftButton and not self.space:
            return self.close_draft()       # der erste Klick hat den letzten Punkt schon gesetzt
        self.mousePressEvent(e)             # schnelles Klicken soll sonst nichts verschlucken

    def mouseMoveEvent(self, e):
        self.mouse = pos = e.position()
        if self.pan:
            self.off = self.pan[2] + pos - self.pan[1]
            self.keep()
        elif self.drag:
            self.dragged(pos)
        elif self.mini_drag:
            return self.mini_go(pos)
        elif self.raster:
            self.paint.move(e)
        else:
            self.hot = self.probe(pos)
        self.shape()
        self.update()
        self.moved.emit()

    def dragged(self, pos):
        d, m = self.drag, self.m
        v = pos - d['pos']
        if not d['live']:
            if max(abs(v.x()), abs(v.y())) < 4 or not d['kind']:
                return
            d['live'] = True
            if d['kind'] == 'move':
                if d.get('whole') and m.pts:
                    m.select(m.sel)
                    self.picked.emit()
                m.begin()
                d['base'] = list(m.polys)
        if d['kind'] == 'move':
            m.shift(round(v.x() / self.zoom), round(v.y() / self.zoom), d['base'])

    def mouseReleaseEvent(self, e):
        self.mouse = pos = e.position()
        if self.pan and e.button() == self.pan[0]:
            self.pan = None
            return self.refresh()
        if self.mini_drag:
            self.mini_drag = False
            return self.refresh()
        if self.raster:
            return self.paint.release(e)
        if not self.drag or e.button() != B.LeftButton:
            return
        d, self.drag, m = self.drag, None, self.m
        if d['kind'] == 'move' and d['live']:
            if m.commit():
                self.changed.emit()
        elif d['kind'] == 'box' and d['live']:
            self.boxed(QRectF(d['pos'], pos).normalized(), d['add'])
        elif d['click']:
            d['click']()
        self.picked.emit()
        self.refresh()

    def boxed(self, r, add):
        """Rahmen: Punkte der gewählten Polygone, ohne Auswahl ganze Polygone."""
        m = self.m
        if m.sel:
            hit = {(p.uid, i) for p in m.chosen() if self.shown(p) for i, q in enumerate(p.pts) if r.contains(self.to_screen(*q))}
            if hit or add:
                return m.select(m.sel, m.pts | hit if add else hit)
        m.select([p.uid for p in m.polys if self.shown(p) and all(r.contains(self.to_screen(*q)) for q in p.pts)])

    def right(self, e):
        if not self.drawing:
            h, m = self.probe(e.position()), self.m
            if h and h[0] == 'punkt' and h[1:] not in m.pts:
                m.select(m.sel, {h[1:]})
            elif h and h[1] not in m.sel:
                m.select([h[1]])
            self.hot = h
            self.picked.emit()
            self.update()
        self.menu.emit(e.globalPosition().toPoint(), self.to_map(e.position()))

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.pixelDelta().y()
        p, d = self.paint, d or e.angleDelta().x()
        soft = p.light and e.modifiers() & M.ControlModifier
        if self.raster and not self.clean and not p.busy and (soft or e.modifiers() & M.ShiftModifier):
            k = (d > 0) - (d < 0)
            if soft:                        # weicher Rand
                p.soft = max(0, min(1, round(p.soft + k * .05, 2)))
            else:                           # Pinselgröße, große Pinsel in größeren Schritten
                p.size = max(1, min(p.max, p.size + k * (1 + p.size // 20)))
            self.picked.emit()
            self.update()
            return e.accept()
        if d and self.m.size[0]:
            if self.pan:
                return
            self.mouse = e.position()
            if self.paint.busy:
                return
            old = self.drag and self.drag['live'] and self.drag['kind'] == 'move'
            if not old:                     # mitten im Ziehen würde ein Zoom den Punkt springen lassen
                self.zoom_at(self.zoom * 1.25 ** (d / 120), e.position())
        e.accept()

    def enterEvent(self, e):
        self.over = True
        if self.window().isActiveWindow() and not isinstance(QApplication.focusWidget(), QLineEdit):
            self.setFocus()

    def leaveEvent(self, e):
        self.over = False
        if not self.drag:
            self.mouse = self.hot = None
        self.update()
        self.moved.emit()

    def focusOutEvent(self, e):
        if e.reason() == Qt.FocusReason.ActiveWindowFocusReason:
            self.hold_space(False)

    def hold_space(self, on):
        self.space = on
        self.shape()

    def shape(self):
        C, h = Qt.CursorShape, self.hot
        ghost = self.clean and self.show_figure and self.sprite
        c = C.ClosedHandCursor if self.pan else C.BlankCursor if ghost else C.OpenHandCursor if self.clean else C.OpenHandCursor if self.space else C.PointingHandCursor if self.in_mini(self.mouse) else C.CrossCursor if self.drawing or self.raster else \
            C.SizeAllCursor if h and (h[0] == 'punkt' or h[0] == 'fläche' and h[1] in self.m.sel) else \
            C.PointingHandCursor if h else C.ArrowCursor
        if self.cursor().shape() != c:
            self.setCursor(QCursor(c))

    # ------------------------------------------------ Tasten
    def event(self, e):
        if e.type() == QEvent.Type.KeyPress and e.key() in (K.Key_Tab, K.Key_Backtab) and self.m.sel and not self.drawing and not self.clean:
            self.m.step_point(-1 if e.key() == K.Key_Backtab else 1)
            self.picked.emit()
            self.refresh()
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        k = e.key()
        if k == K.Key_Space:
            if not e.isAutoRepeat():
                self.hold_space(True)
        elif self.clean:
            self.leave.emit() if k == K.Key_Escape else super().keyPressEvent(e)
        elif self.raster:
            if not self.paint.key(e):
                super().keyPressEvent(e)
        elif k in ARROWS:
            n = 10 if e.modifiers() & M.ShiftModifier else 1
            self.nudge(ARROWS[k][0] * n, ARROWS[k][1] * n, e.isAutoRepeat())
        elif k == K.Key_Escape:
            self.escape()
        elif k in (K.Key_Return, K.Key_Enter) and self.drawing:
            self.close_draft()
        elif k == K.Key_Backspace and self.drawing:
            self.back()
        elif k in (K.Key_Delete, K.Key_Backspace):
            self.remove()
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == K.Key_Space and not e.isAutoRepeat():
            self.hold_space(False)
        else:
            super().keyReleaseEvent(e)

    def back(self):
        if self.draft:
            self.draft.pop()
        self.refresh()

    def escape(self):
        if self.drag:
            self.m.cancel()
            self.drag = None
        elif self.drawing:
            if self.draft:
                self.draft = []
            else:
                return self.draw_mode(False)
        elif self.m.pts:
            self.m.select(self.m.sel)
        else:
            self.m.select()
        self.picked.emit()
        self.refresh()

    def nudge(self, dx, dy, repeat):
        if self.drag:
            return
        if self.drawing:
            if self.draft:
                x, y = self.draft[-1]
                self.draft[-1] = max(0, min(self.m.size[0], x + dx)), max(0, min(self.m.size[1], y + dy))
            return self.refresh()
        self.do(lambda m: m.shift(dx, dy), 'pfeil' if repeat else None, start='pfeil')

    def remove(self):
        if not self.drag and not self.drawing and self.m.sel:
            self.do(lambda m: m.delete())

    def do(self, fn, key=None, start=None):
        """Eine Änderung mit Rückgängig. start: Gehaltene Tasten danach gehören zu diesem Schritt."""
        m = self.m
        m.begin(key)
        t = fn(m)
        if m.commit() and start:
            m.key = start
        self.changed.emit()
        self.picked.emit()
        self.refresh()
        if isinstance(t, str) and t:
            self.say.emit(t)

    # ------------------------------------------------ Anzeige
    def paths(self, p):
        """(Fläche, grüne Linie, Baseline) in Kartenkoordinaten, gemerkt solange sich nichts ändert."""
        c = self.cache.get(p.uid)
        if not c or c[0] is not p:
            v = [QPointF(x + .5, y + .5) for x, y in p.pts]
            body = QPainterPath()
            body.addPolygon(QPolygonF(v[2:] if p.hover else v))
            body.closeSubpath()
            line = QPolygonF(v[2:] + v[2:3] if p.hover else v[1:] + v[:1])
            c = self.cache[p.uid] = (p, body, line, QPolygonF(v[:2]))
        return c[1:]

    @staticmethod
    def pen(color, w, dash=False):
        q = QPen(color, w)
        q.setCosmetic(True)
        q.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        if dash:
            q.setDashPattern([3, 2.5])
        return q

    def paintEvent(self, e):
        g = QPainter(self)
        g.fillRect(self.rect(), QColor('#0b0f0d'))
        W, H = self.m.size
        if not W:
            g.setPen(QColor('#a9b6ae'))
            g.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr('WED öffnen (Strg+O) oder hier hineinziehen.'))
            return
        z = self.zoom
        self.paint_map(g, W, H, z)
        if self.clean:                      # nur Area und Figur, wie im Spiel
            g.translate(self.off)
            g.scale(z, z)
            return self.paint_figure(g) if self.show_figure and self.mouse and not self.pan else None
        for p in self.maps:
            p.draw(g)
        if self.show_tiles:
            self.paint_tiles(g, W, H, z)
        view = QRectF(-self.off.x() / z, -self.off.y() / z, self.width() / z, self.height() / z)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        polys = [p for p in self.walls.polys if self.shown(p) and view.intersects(
            QRectF(*(b := p.box())[:2], b[2] - b[0] + 1, b[3] - b[1] + 1))]
        g.save()
        g.translate(self.off)
        g.scale(z, z)
        sel = set(self.walls.sel)
        hot = self.hot[1] if self.hot and self.hot[0] == 'fläche' else None
        for p in sorted(polys, key=lambda p: p.uid in sel):
            body, line, base = self.paths(p)
            on = p.uid in sel
            if p.uid in self.white:
                g.fillPath(body, QColor('#ffffff'))
            elif on or p.uid == hot:
                g.fillPath(body, QColor(0, 230, 64, 46 if on else 24))
            for pen in (self.pen(QColor(0, 0, 0, 130), 4 if on else 3), self.pen(BRIGHT if on else GREEN, 2 if on else 1.4)):
                g.setPen(pen)
                g.drawPolyline(line)
            g.setPen(self.pen(QColor(0, 0, 0, 130), 5))
            g.drawPolyline(base)
            g.setPen(self.pen(RED, 3, not p.based))
            g.drawPolyline(base)
        for p in self.maps:
            p.draw_shapes(g)
        if self.show_missed and not self.paint.on:
            self.paint_missed(g)
        if self.show_figure and self.mouse and not self.drag and not self.pan:
            self.paint_figure(g)
        g.restore()
        self.paint_handles(g)
        self.paint.draw_tools(g)
        if self.show_numbers:
            self.paint_numbers(g, polys, sel)
        if self.drawing:
            self.paint_draft(g)
        self.paint_mini(g)
        d = self.drag
        if d and d['live'] and d['kind'] == 'box' and self.mouse:
            g.setPen(QPen(QColor('#b9c1f2'), 1, Qt.PenStyle.DashLine))
            g.setBrush(QColor(92, 104, 184, 40))
            g.drawRect(QRectF(d['pos'], self.mouse).normalized())

    def paint_map(self, g, W, H, z):
        full = QRectF(self.off.x(), self.off.y(), W * z, H * z)
        if not self.levels:
            g.fillRect(full, QColor('#1b2320'))
            return
        n = 0
        while n + 1 < len(self.levels) and z * 2 ** (n + 1) <= 1:
            n += 1
        pm = self.levels[n]
        sx, sy = pm.width() / W, pm.height() / H
        # nur den sichtbaren Teil, auf ganze Bildpunkte erweitert
        x0, y0 = max(0, math.floor(-self.off.x() / z * sx)), max(0, math.floor(-self.off.y() / z * sy))
        x1 = min(pm.width(), math.ceil((self.width() - self.off.x()) / z * sx) + 1)
        y1 = min(pm.height(), math.ceil((self.height() - self.off.y()) / z * sy) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        g.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, z < 1)
        g.drawPixmap(QRectF(self.off.x() + x0 / sx * z, self.off.y() + y0 / sy * z, (x1 - x0) / sx * z, (y1 - y0) / sy * z),
                     pm, QRectF(x0, y0, x1 - x0, y1 - y0))
        if self.clean:
            return
        if z >= 12:                         # Pixelraster
            g.setPen(QColor(255, 255, 255, 26))
            for x in range(max(0, x0), x1 + 1):
                a = self.off.x() + x * z
                g.drawLine(QPointF(a, max(0, full.top())), QPointF(a, min(self.height(), full.bottom())))
            for y in range(max(0, y0), y1 + 1):
                b = self.off.y() + y * z
                g.drawLine(QPointF(max(0, full.left()), b), QPointF(min(self.width(), full.right()), b))
        if z >= 8 and self.mouse and not self.pan and not self.paint.on:      # dieser Bildpunkt wird getroffen
            x, y = self.to_map(self.mouse)
            g.setPen(QColor(255, 255, 255, 150))
            g.drawRect(QRectF(x * z + self.off.x(), y * z + self.off.y(), z, z))

    def paint_tiles(self, g, W, H, z):
        """Raster der 64er-Tiles, auf hellem und dunklem Grund sichtbar."""
        t, ox, oy = TILE * z, self.off.x(), self.off.y()
        if t < 7:
            return
        x0, x1, y0, y1 = max(0, ox), min(self.width(), ox + W * z), max(0, oy), min(self.height(), oy + H * z)
        a = 1 if t > 24 else .6
        for d, c in ((1, QColor(0, 0, 0, round(110 * a))), (0, QColor(150, 215, 255, round(120 * a)))):
            g.setPen(QPen(c, 1))
            for i in range(max(0, int(-ox / t)), min(W // TILE, int((self.width() - ox) / t) + 1) + 1):
                x = round(ox + i * t) + d + .5
                g.drawLine(QPointF(x, y0), QPointF(x, y1))
            for i in range(max(0, int(-oy / t)), min(H // TILE, int((self.height() - oy) / t) + 1) + 1):
                y = round(oy + i * t) + d + .5
                g.drawLine(QPointF(x0, y), QPointF(x1, y))

    def skipped(self, p):
        """Tiles, die DLTCEP beim Overlay auslassen würde; gemerkt, solange sich das Polygon nicht ändert."""
        c = self.gaps.get(p.uid)
        if not c or c[0] is not p:
            c = self.gaps[p.uid] = (p, missed(p.pts, self.m.size[0] // TILE, self.m.size[1] // TILE))
        return c[1]

    def paint_missed(self, g):
        for p in self.m.chosen():
            if self.shown(p):
                for c, r in self.skipped(p):
                    g.setPen(self.pen(QColor('#ff9d2e'), 3))
                    g.setBrush(QColor(255, 157, 46, 60))
                    g.drawRect(QRectF(c * TILE, r * TILE, TILE, TILE))
        g.setBrush(Qt.BrushStyle.NoBrush)

    def handle(self, g, s, color, on, hot):
        r = 6 if hot else 4.5 if on else 3.5
        g.setPen(QPen(QColor(0, 0, 0, 200), 1.2))
        g.setBrush(QColor('#ffffff') if hot else QColor('#ffffff' if color == YELLOW else '#ffe14d') if on else color)
        g.drawRect(QRectF(s.x() - r, s.y() - r, 2 * r, 2 * r))
        if hot or on:
            g.setPen(QPen(color, 2))
            g.setBrush(Qt.BrushStyle.NoBrush)
            g.drawRect(QRectF(s.x() - r - 2, s.y() - r - 2, 2 * r + 4, 2 * r + 4))

    def paint_handles(self, g):
        for p in self.m.chosen():
            if self.shown(p):
                for i, q in reversed(list(enumerate(p.pts))):
                    self.handle(g, self.to_screen(*q), YELLOW if self.paint.on else RED if i < 2 else GREEN, (p.uid, i) in self.m.pts, self.hot == ('punkt', p.uid, i))
        h = self.hot
        if h and h[0] == 'kante' and self.mouse:        # hier entstünde ein Punkt
            s = self.to_screen(*self.to_map(self.mouse))
            g.setPen(QPen(QColor(0, 0, 0, 200), 4))
            for w in (4, 2):
                g.setPen(QPen(QColor(0, 0, 0, 200) if w == 4 else QColor('#fff'), w))
                g.drawLine(s - QPointF(6, 0), s + QPointF(6, 0))
                g.drawLine(s - QPointF(0, 6), s + QPointF(0, 6))

    def paint_numbers(self, g, polys, sel):
        f = QFont(self.font())
        f.setPixelSize(15)
        f.setBold(True)
        num = {p.uid: i for i, p in enumerate(self.walls.polys)}
        for p in polys:
            v = p.body
            s = self.to_screen(sum(x for x, _ in v) / len(v), sum(y for _, y in v) / len(v))
            t = QPainterPath()
            t.addText(0, 0, f, str(num[p.uid]))
            t.translate(s - t.boundingRect().center())
            g.strokePath(t, QPen(QColor(0, 0, 0, 220), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            g.fillPath(t, QColor('#ffe14d') if p.uid in sel else QColor('#fff'))

    def paint_draft(self, g):
        s = [self.to_screen(*q) for q in self.draft]
        close = bool(self.mouse) and self.near_first(self.mouse)
        tip = s[0] if close else self.to_screen(*self.to_map(self.mouse)) if self.mouse else None
        line = s + ([tip] if tip else [])
        for c, w in ((QColor(0, 0, 0, 130), 4), (None, 2)):
            for i, (a, b) in enumerate(zip(line, line[1:])):
                color = c or (YELLOW if self.paint.on else RED if i == 0 else BRIGHT)
                g.setPen(QPen(color, w + (i == 0 and not self.paint.on)))
                g.drawLine(a, b)
            if tip and len(s) > 1 and not close:        # so würde es sich schließen
                g.setPen(QPen(c or QColor(125, 255, 155, 130), w - 1 if c is None else w - 2, Qt.PenStyle.DotLine))
                g.drawLine(tip, s[0])
        for i, q in enumerate(s):
            self.handle(g, q, YELLOW if self.paint.on else RED if i < 2 else GREEN, False, i == 0 and close)

    # ------------------------------------------------ Miniatur
    def mini(self):
        """(Karte, Rechteck auf dem Bildschirm) oder None."""
        p = self.paint if self.paint.on else self.search
        W, H = self.walls.size
        if self.clean or not self.show_mini or not W or not p.map or not (p.on or p.show):
            return None
        s = min(240 / W, 190 / H)
        return p, QRectF(12, self.height() - H * s - 12, W * s, H * s)

    def in_mini(self, pos):
        m = self.mini()
        return bool(m and pos is not None and m[1].contains(pos))

    def mini_go(self, pos):
        """Den Ausschnitt an diese Stelle der Miniatur holen."""
        r, (W, H) = self.mini()[1], self.walls.size
        x, y = (pos.x() - r.x()) / r.width() * W, (pos.y() - r.y()) / r.height() * H
        self.off = QPointF(self.width() / 2 - x * self.zoom, self.height() / 2 - y * self.zoom)
        self.keep()
        self.refresh()

    def paint_mini(self, g):
        m = self.mini()
        if not m:
            return
        (p, r), (W, H) = m, self.walls.size
        g.save()
        g.setPen(QPen(QColor(0, 0, 0, 200), 6))
        g.setBrush(QColor('#39413d'))
        g.drawRect(r)
        g.setClipRect(r)
        g.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, r.width() < p.cells.shape[1])
        rows, cols = p.cells.shape[:2]
        g.drawPixmap(QRectF(r.x(), r.y(), r.width() * cols * 16 / W, r.height() * rows * 12 / H), p.image(), QRectF(0, 0, cols, rows))
        k = r.width() / W
        g.setBrush(Qt.BrushStyle.NoBrush)
        view = QRectF(r.x() - self.off.x() / self.zoom * k, r.y() - self.off.y() / self.zoom * k,
                      self.width() / self.zoom * k, self.height() / self.zoom * k).intersected(r.adjusted(1, 1, -1, -1))
        for c, w in ((QColor(0, 0, 0), 3), (QColor('#ffb347'), 1.4)):
            g.setPen(QPen(c, w))
            g.drawRect(view)
        g.setClipping(False)
        g.setPen(QPen(QColor('#7d8c84'), 1.2))
        g.drawRect(r)
        g.restore()

    def animate(self):
        """Nächstes Bild der Testfigur."""
        if not self.sprite or not self.show_figure or self.mouse is None or not self.isVisible():
            return
        self.tick += 1
        z = self.zoom
        self.update(QRectF(self.mouse.x() - 60 * z - 4, self.mouse.y() - 90 * z - 4, 120 * z + 8, 115 * z + 8).toAlignedRect())

    def frame(self, light):
        """(beleuchtetes Bild, Mitte x, Mitte y) der Testfigur; light None: einfarbiger Umriss."""
        frames, order = self.sprite
        i = order[self.tick % len(order)]
        px, cx, cy = frames[i]
        pm = self.lit.get((i, light))
        if pm is None:
            if len(self.lit) > 300:
                self.lit.clear()
            a = figure.lit(px, light or (0, 0, 0))
            if light is None:
                a[..., :3] = (255, 179, 71)
            pm = self.lit[i, light] = QPixmap.fromImage(
                QImage(a.data, a.shape[1], a.shape[0], 4 * a.shape[1], QImage.Format.Format_RGBA8888).copy())
        return pm, cx, cy

    def paint_figure(self, g):
        """Testfigur: von Wänden verdeckte Teile sind blass, das Licht kommt aus der Lightmap."""
        x, y = self.to_map(self.mouse)
        up = self.height_.offset(x, y)
        glow = self.light.at(x, y) if self.shine else (255, 255, 255)
        if self.sprite:
            return self.paint_sprite(g, x, y, up, glow)
        paint = QColor(255 * glow[0] // 255, 179 * glow[1] // 255, 71 * glow[2] // 255)
        fig = QPainterPath()
        fig.setFillRule(Qt.FillRule.WindingFill)
        fig.addEllipse(QPointF(x, y - 53), 4.5, 5.5)
        fig.addRoundedRect(QRectF(x - 9, y - 48, 18, 27), 5, 5)
        fig.addRoundedRect(QRectF(x - 7, y - 25, 6, 26), 2, 2)
        fig.addRoundedRect(QRectF(x + 1, y - 25, 6, 26), 2, 2)
        fig = fig.simplified().translated(0, -up)       # die Heightmap hebt die Figur, nicht den Kreis
        full, half = QPainterPath(), QPainterPath()
        for p in self.walls.polys:
            if len(p.pts) > 2 and p.behind(x, y):
                body = self.paths(p)[0]
                if body.intersects(fig.boundingRect()):
                    if p.flags & SEMI:
                        half = half.united(fig.intersected(body))
                    else:
                        full = full.united(fig.intersected(body))
        g.setPen(self.pen(QColor('#4cff7a'), 2))
        g.setBrush(Qt.BrushStyle.NoBrush)
        g.drawEllipse(QPointF(x, y), 13, 9)
        g.fillPath(fig.subtracted(full).subtracted(half), paint)
        paint.setAlpha(130)
        g.fillPath(half.subtracted(full), paint)
        g.setPen(self.pen(QColor(255, 179, 71, 170), 1))
        g.drawPath(fig)

    def paint_sprite(self, g, x, y, up, glow):
        pm, cx, cy = self.frame(glow)
        r = QRectF(x - cx, y - cy - up, pm.width(), pm.height())
        full, half = QPainterPath(), QPainterPath()
        for p in self.walls.polys:
            if len(p.pts) > 2 and p.behind(x, y):
                body = self.paths(p)[0]
                if body.intersects(r):
                    if p.flags & SEMI:
                        half = half.united(body)
                    else:
                        full = full.united(body)
        g.save()
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.setPen(self.pen(QColor('#4cff7a'), 2))
        g.setBrush(Qt.BrushStyle.NoBrush)
        g.drawEllipse(QPointF(x, y), 16, 12)
        g.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        g.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.zoom < 1)
        box = QPainterPath()
        box.addRect(r)
        full, half = box.intersected(full), box.intersected(half)
        ghost = self.frame(None)[0]
        for part, a, pm in ((box.subtracted(full).subtracted(half), 1, pm), (half.subtracted(full), .6, pm), (full, 0 if self.clean else .4, ghost)):
            if a and not part.isEmpty():
                g.save()
                g.setClipPath(part, Qt.ClipOperation.IntersectClip)
                g.setOpacity(a)
                g.drawPixmap(r, pm, QRectF(pm.rect()))
                g.restore()
        g.restore()
