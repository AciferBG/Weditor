"""Bearbeitungsstand: Polygone, Auswahl, Rückgängig. Ohne Qt."""
import json

from lang import tr
from wed import Poly

MARK = 'WED-Polygone 1'


class Model:
    def __init__(self, polys=(), size=(0, 0), kind=Poly, log=None):
        self.kind, self.log = kind, log         # log: wird bei jedem neuen Schritt aufgerufen
        self.polys, self.size = list(polys), size
        self.saved = list(self.polys)
        self.sel, self.pts = [], set()          # gewählte uids, gewählte Punkte (uid, Nummer)
        self.undo_stack, self.redo_stack = [], []
        self.before, self.key = None, None

    @property
    def dirty(self):
        return self.polys != self.saved

    def get(self, uid):
        return next((p for p in self.polys if p.uid == uid), None)

    def number(self, uid):
        return next((i for i, p in enumerate(self.polys) if p.uid == uid), -1)

    def chosen(self):
        s = set(self.sel)
        return [p for p in self.polys if p.uid in s]

    # ------------------------------------------------ Rückgängig
    def state(self):
        return list(self.polys), list(self.sel), set(self.pts)

    def begin(self, key=None):
        """Beginn einer Änderung. Gleicher Schlüssel direkt danach: gehört zum selben Schritt."""
        if self.before is None:
            self.before = self.state()
        self.newkey = key

    def commit(self):
        b, self.before = self.before, None
        if b is None or b[0] == self.polys:
            return False
        if not (self.newkey and self.newkey == self.key):
            self.undo_stack.append(b)
            del self.undo_stack[:-500]
            if self.log:
                self.log()
        self.key = self.newkey
        self.redo_stack.clear()
        return True

    def cancel(self):
        if self.before:
            self.polys, self.sel, self.pts = self.before
            self.before = None

    def undo(self, back=True):
        a, b = (self.undo_stack, self.redo_stack) if back else (self.redo_stack, self.undo_stack)
        if not a:
            return False
        b.append(self.state())
        self.polys, self.sel, self.pts = a.pop()
        self.key = None
        return True

    # ------------------------------------------------ Auswahl
    def select(self, uids=(), pts=()):
        self.sel, self.pts, self.key = list(uids), set(pts), None

    def step_point(self, d):
        """Zum nächsten Punkt des Polygons (Tab)."""
        ps = self.chosen()
        if len(ps) == 1 and ps[0].pts:
            p = ps[0]
            now = sorted(i for _, i in self.pts)
            n = (now[-1 if d > 0 else 0] + d) % len(p.pts) if now else 0
            self.select([p.uid], [(p.uid, n)])

    # ------------------------------------------------ Ändern
    def put(self, new):
        by = {p.uid: p for p in new}
        self.polys = [by.get(p.uid, p) for p in self.polys]

    def moving(self):
        """Was sich bewegt: gewählte Punkte, sonst ganze Polygone. {uid: Menge der Punkte}"""
        if self.pts:
            out = {}
            for u, i in self.pts:
                out.setdefault(u, set()).add(i)
            return out
        return {p.uid: set(range(len(p.pts))) for p in self.chosen()}

    def shift(self, dx, dy, base=None):
        """Verschieben, gerechnet ab base (Stand vor dem Ziehen). Am Kartenrand ist Schluss."""
        src = {p.uid: p for p in (base or self.polys)}
        mv = self.moving()
        xy = [src[u].pts[i] for u, s in mv.items() for i in s]
        if not xy:
            return
        lim = []
        for d, k in ((dx, 0), (dy, 1)):
            lo, hi = min(p[k] for p in xy), max(p[k] for p in xy)
            lim.append(max(d, min(0, -lo)) if d < 0 else min(d, max(0, self.size[k] - hi)))
        dx, dy = lim
        self.put([src[u].with_(pts=tuple((x + dx, y + dy) if i in s else (x, y) for i, (x, y) in enumerate(src[u].pts)))
                  for u, s in mv.items()])

    def set_xy(self, axis, v):
        v = max(0, min(self.size[axis], v))
        out = []
        for u in {u for u, _ in self.pts}:
            p = self.get(u)
            out.append(p.with_(pts=tuple(((v, q[1]) if axis == 0 else (q[0], v)) if (u, i) in self.pts else q
                                         for i, q in enumerate(p.pts))))
        self.put(out)

    def insert(self, uid, i, xy):
        """Neuer Punkt hinter Punkt i."""
        p = self.get(uid)
        self.put([p.with_(pts=p.pts[:i + 1] + (xy,) + p.pts[i + 1:])])
        self.select([uid], [(uid, i + 1)])

    def add(self, pts, flags=0, height=255):
        p = self.kind(flags, height, tuple(pts))
        self.polys = self.polys + [p]
        self.select([p.uid])
        return p

    def delete(self):
        """Gewählte Punkte löschen, sonst die gewählten Polygone. Gibt eine Meldung zurück, wenn es nicht geht."""
        if not self.pts:
            s = set(self.sel)
            self.polys = [p for p in self.polys if p.uid not in s]
            self.select()
            return ''
        out = []
        for u, s in self.moving().items():
            p = self.get(u)
            rest = tuple(q for i, q in enumerate(p.pts) if i not in s)
            if p.hover and s & {0, 1}:
                return tr('Bei Hovering sind Punkt 1 und 2 die Baseline. Sie lassen sich verschieben, aber nicht löschen.')
            if len(rest) < (5 if p.hover else 3):
                return tr('Ein Polygon braucht mindestens drei Punkte. Zum Löschen des ganzen Polygons zuerst Esc drücken.')
            out.append(p.with_(pts=rest))
        self.put(out)
        self.select(self.sel)
        return ''

    def mirror(self, axis):
        """Um die eigene Mitte spiegeln. Die Reihenfolge der Punkte und damit die Baseline bleibt."""
        ps = [p for p in self.chosen() if p.pts]
        if not ps:
            return
        b = [p.box() for p in ps]
        s = min(x[axis] for x in b) + max(x[axis + 2] for x in b)
        self.put([p.with_(pts=tuple((s - x, y) if axis == 0 else (x, s - y) for x, y in p.pts)) for p in ps])

    def rebase(self, uid, i):
        """Die Kante hinter Punkt i wird zur Baseline."""
        p = self.get(uid)
        if not p.hover:
            self.put([p.with_(pts=p.pts[i:] + p.pts[:i])])
            self.select([uid])

    def set_flag(self, bit, on):
        self.put([p.with_(flags=p.flags | bit if on else p.flags & ~bit) for p in self.chosen()])

    def set_flags(self, v):
        self.put([p.with_(flags=v) for p in self.chosen()])

    # ------------------------------------------------ Zwischenablage
    def copy(self):
        return json.dumps({'art': MARK, 'karte': self.kind is not Poly, 'polygone': [[p.flags, p.height, p.pts] for p in self.chosen() if p.pts]})

    @staticmethod
    def readable(text):
        try:
            d = json.loads(text)
            out = [(int(f) & 255, int(h) & 255, tuple((int(x), int(y)) for x, y in v)) for f, h, v in d['polygone']]
            return out if d['art'] == MARK and all(len(v) > 2 for _, _, v in out) else []
        except (ValueError, TypeError, KeyError):
            return []

    @staticmethod
    def from_map(text):
        """Stammt der Inhalt der Zwischenablage von einer Searchmap oder Heightmap?"""
        return bool(json.loads(text).get('karte'))

    def paste(self, items, at):
        """Mitte des Eingefügten auf at setzen, dabei auf der Karte bleiben."""
        xs, ys = [x for _, _, v in items for x, _ in v], [y for _, _, v in items for _, y in v]
        d = []
        for vals, c, m in ((xs, at[0], self.size[0]), (ys, at[1], self.size[1])):
            lo, hi = min(vals), max(vals)
            d.append(max(-lo, min(m - hi, c - (lo + hi) // 2)))
        new = [self.kind(f, h, tuple((x + d[0], y + d[1]) for x, y in v)) for f, h, v in items]
        self.polys = self.polys + new
        self.select([p.uid for p in new])
