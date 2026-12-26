"""WED V1.3 lesen und schreiben. Geändert werden nur Wandpolygone, Punkte und Wallgroups. Ohne Qt."""
import itertools
import struct
from dataclasses import dataclass, field, replace
from pathlib import Path

from files import EditorError
from lang import tr

SHADE, SEMI, HOVER, ANIMS, DOOR = 1, 2, 4, 8, 0x80
FIELD_W, FIELD_H = 640, 480         # eine Wallgroup: 10 x 7,5 Tiles
uids = itertools.count(1)


@dataclass(frozen=True)
class Poly:
    flags: int
    height: int
    pts: tuple
    uid: int = field(default_factory=lambda: next(uids), compare=False)

    @property
    def hover(self):
        """Hovering wall: Punkt 1 und 2 sind nur die Baseline und gehören nicht zur Fläche."""
        return bool(self.flags & HOVER) and len(self.pts) >= 5

    @property
    def body(self):
        return self.pts[2:] if self.hover else self.pts

    @property
    def based(self):
        """Wirkt die Baseline?"""
        return bool(self.flags & (SHADE | HOVER))

    def box(self):
        xs, ys = [p[0] for p in self.pts], [p[1] for p in self.pts]
        return min(xs), min(ys), max(xs), max(ys)

    def behind(self, x, y):
        """Steht jemand mit den Füßen auf (x, y) hinter dieser Wand? Gleiche Regel wie in GemRB."""
        if self.flags & DOOR or len(self.pts) < 3:
            return False
        if not self.based:
            return True
        b, a = sorted(self.pts[:2])
        return (b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1]) > 0

    def with_(self, **k):
        return replace(self, **k)


@dataclass(frozen=True)
class MapPoly(Poly):
    """Polygon auf Searchmap oder Heightmap: flags ist die Farbnummer, Baseline und Hovering gibt es nicht."""
    hover, based = False, False


def inside(pts, x, y):
    hit, (x1, y1) = False, pts[-1]
    for x2, y2 in pts:
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
        x1, y1 = x2, y2
    return hit


def cuts(a, b, x0, y0, x1, y1):
    """Berührt die Strecke a-b das Rechteck (Ränder zählen mit)?"""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q < 0:
                return False
        elif p < 0:
            t0 = max(t0, q / p)
        else:
            t1 = min(t1, q / p)
        if t0 > t1:
            return False
    return True


def touches(pts, x0, y0, x1, y1):
    return any(cuts(a, b, x0, y0, x1, y1) for a, b in zip(pts, pts[1:] + pts[:1])) or inside(pts, x0 + .5, y0 + .5)


class Wed:
    def __init__(self, path):
        self.path = Path(path)
        try:
            self.raw = self.path.read_bytes()
        except OSError as e:
            raise EditorError(tr('{} lässt sich nicht lesen: {}', self.path.name, e.strerror)) from None
        self.parse()

    def u(self, f, o):
        return struct.unpack_from('<' + f, self.raw, o)

    def parse(self):
        d = self.raw
        if d[:8] != b'WED V1.3':
            raise EditorError(tr('{} ist keine WED V1.3.', self.path.name))
        try:
            self._parse()
        except struct.error:
            raise EditorError(tr('{} ist beschädigt: Ein Verweis zeigt hinter das Dateiende.', self.path.name)) from None

    def _parse(self):
        u = self.u
        self.n_ovl, self.n_door, self.o_ovl, self.o_sec, self.o_door, self.o_dtile = u('6I', 8)
        self.n_wall, self.o_poly, self.o_vert, self.o_wg, self.o_idx = u('5I', self.o_sec)
        self.w, self.h = u('HH', self.o_ovl)
        self.tis = self.raw[self.o_ovl + 4:self.o_ovl + 12].split(b'\0')[0].decode('latin-1').strip()
        self.o_tmap, self.o_tidx = u('II', self.o_ovl + 16)
        if not self.w or not self.h:
            raise EditorError(tr('{} hat keine Kartengröße.', self.path.name))
        self.cols, self.rows = (self.w + 9) // 10, (self.h * 2 + 14) // 15
        self.groups = []
        for i in range(self.cols * self.rows):
            s, c = u('HH', self.o_wg + 4 * i)
            self.groups.append(list(u(f'{c}H', self.o_idx + 2 * s)) if c else [])
        self.doors = []             # je Tür: (Datensatz, [Offsets offen], [Offsets geschlossen])
        for i in range(self.n_door):
            o = self.o_door + 26 * i
            n1, n2, o1, o2 = u('HHII', o + 14)
            self.doors.append((o, [o1 + 18 * k for k in range(n1)], [o2 + 18 * k for k in range(n2)]))
        self.door_offs = sorted({x for _, a, b in self.doors for x in a + b})
        self.wall_heads = [self.head(self.o_poly + 18 * i) for i in range(self.n_wall)]
        self.polys = [Poly(f, h, self.points(s, c)) for s, c, f, h, *_ in self.wall_heads]
        end = self.o_poly + 18 * self.n_wall
        if any(self.o_poly <= x < end for x in self.door_offs):
            raise EditorError(tr('{}: Tür- und Wandpolygone überschneiden sich. Diese WED kann der Editor nicht sicher ändern.', self.path.name))

    def head(self, o):
        return self.u('IIBBHHHH', o)

    def points(self, s, c):
        v = self.u(f'{2 * c}H', self.o_vert + 4 * s)
        return tuple(zip(v[::2], v[1::2]))

    @property
    def size(self):
        return self.w * 64, self.h * 64

    def tiles(self):
        """Erste Tile-Nummer je Zelle der Grundkarte."""
        n = self.w * self.h
        try:
            st = [self.u('H', self.o_tmap + 10 * i)[0] for i in range(n)]
            return [self.u('H', self.o_tidx + 2 * s)[0] for s in st]
        except struct.error:
            raise EditorError(tr('{}: Die Kacheltabelle ist unvollständig.', self.path.name)) from None

    # ------------------------------------------------ Schreiben
    def fields(self, polys):
        out = [[] for _ in self.groups]
        for n, p in enumerate(polys):
            if len(p.body) < 3:
                continue
            shapes = {p.pts, p.body}            # wie DLTCEP: bei Hovering zählt auch die Baseline mit
            xs, ys = [q[0] for q in p.pts], [q[1] for q in p.pts]
            for r in range(max(0, min(ys) // FIELD_H), min(self.rows - 1, max(ys) // FIELD_H) + 1):
                for c in range(max(0, min(xs) // FIELD_W), min(self.cols - 1, max(xs) // FIELD_W) + 1):
                    x, y = c * FIELD_W, r * FIELD_H
                    if any(touches(v, x, y, x + FIELD_W - 1, y + FIELD_H - 1) for v in shapes):
                        out[r * self.cols + c].append(n)
        return out

    def build(self, polys):
        """Neue Datei als Bytes. Alle übrigen Abschnitte wandern unverändert mit."""
        doors = [self.head(o) for o in self.door_offs]
        heads, verts = b'', b''
        n = 0
        for i, p in enumerate(polys):
            if p.pts:
                x0, y0, x1, y1 = p.box()
                heads += struct.pack('<IIBBHHHH', n, len(p.pts), p.flags, p.height, x0, x1, y0, y1)
            else:
                heads += struct.pack('<IIBBHHHH', n, 0, p.flags, p.height, *[0xffff] * 4)
            verts += struct.pack(f'<{2 * len(p.pts)}H', *[v for q in p.pts for v in q])
            n += len(p.pts)
        for s, c, *rest in doors:
            heads += struct.pack('<IIBBHHHH', n, c, *rest)
            verts += self.raw[self.o_vert + 4 * s:self.o_vert + 4 * (s + c)]
            n += c
        # Wallgroups: Wände neu zuordnen, Verweise auf Türpolygone mitnehmen
        old_door = {(o - self.o_poly) // 18: k for k, o in enumerate(self.door_offs)
                    if o >= self.o_poly and (o - self.o_poly) % 18 == 0}
        same = [(p.flags & HOVER, p.pts) for p in polys] == [(p.flags & HOVER, p.pts) for p in self.polys]
        new = [[i for i in g if i < self.n_wall] for g in self.groups] if same else self.fields(polys)
        groups, idx = b'', []
        for g, old in zip(new, self.groups):
            g = g + [len(polys) + old_door[i] for i in old if i in old_door]
            groups += struct.pack('<HH', len(idx), len(g))
            idx += g
        if len(idx) > 0xffff or len(polys) + len(doors) > 0xffff:
            raise EditorError(tr('Zu viele Polygone für das WED-Format.'))
        n_idx = max((self.u('HH', self.o_wg + 4 * i)[0] + len(g) for i, g in enumerate(self.groups) if g), default=0)
        vhi = max([s + c for s, c, *_ in self.wall_heads + doors if c], default=0)
        old = {'wg': [(self.o_wg, 4 * len(self.groups))],
               'poly': [(self.o_poly, 18 * self.n_wall)] + [(o, 18) for o in self.door_offs],
               'idx': [(self.o_idx, 2 * n_idx)], 'vert': [(self.o_vert, 4 * vhi)]}
        data = {'wg': groups, 'poly': heads, 'idx': struct.pack(f'<{len(idx)}H', *idx), 'vert': verts}
        gone = sorted((a, a + n) for v in old.values() for a, n in v if n)
        if any(a[1] > b[0] for a, b in zip(gone, gone[1:])):
            raise EditorError(tr('{}: Abschnitte der WED überschneiden sich. Der Editor ändert sie deshalb nicht.', self.path.name))
        fixed = [(0, 32), (self.o_ovl, 24 * self.n_ovl), (self.o_sec, 20), (self.o_door, 26 * self.n_door),
                 (self.o_tmap, 10 * self.w * self.h)]
        if any(n and a < g[1] and g[0] < a + n for a, n in fixed for g in gone):
            raise EditorError(tr('{}: Abschnitte der WED überschneiden sich. Der Editor ändert sie deshalb nicht.', self.path.name))

        def shift(o):
            return o - sum(min(b, o) - a for a, b in gone if a < o)
        rest, pos = bytearray(), 0
        for a, b in gone:
            rest += self.raw[pos:a]
            pos = b
        rest += self.raw[pos:]
        at, tail = {}, b''
        for k in sorted(old, key=lambda k: old[k][0][0]):
            at[k] = len(rest) + len(tail)
            tail += data[k]
        struct.pack_into('<4I', rest, 16, *[shift(x) for x in (self.o_ovl, self.o_sec, self.o_door, self.o_dtile)])
        for i in range(self.n_ovl):
            o = shift(self.o_ovl) + 24 * i + 16
            struct.pack_into('<II', rest, o, *[shift(x) for x in struct.unpack_from('<II', rest, o)])
        struct.pack_into('<5I', rest, shift(self.o_sec), len(polys), at['poly'], at['vert'], at['wg'], at['idx'])
        base = at['poly'] + 18 * len(polys)

        def door_ref(o):            # Türen ohne Polygone zeigen oft nur auf eine Stelle der Tabelle
            if o in self.door_offs:
                return base + 18 * self.door_offs.index(o)
            if o == self.o_poly + 18 * (self.n_wall + len(doors)):
                return base + 18 * len(doors)
            return shift(o)
        for o, _, _ in self.doors:
            struct.pack_into('<II', rest, shift(o) + 18, *[door_ref(x) for x in self.u('II', o + 18)])
        return bytes(rest) + tail

    def checked(self, polys):
        """build() mit Gegenlesen: Stimmt etwas nicht, wird nichts geschrieben."""
        W, H = self.size
        for i, p in enumerate(polys):
            if any(not 0 <= v <= 0xffff for q in p.pts for v in q):
                raise EditorError(tr('Polygon {} liegt außerhalb der Karte.', i))
        data = self.build(polys)
        new = Wed.__new__(Wed)
        new.path, new.raw = self.path, data
        new.parse()

        def rest(w):
            dt = [(w.raw[o:o + 14], [w.raw[x + 8:x + 18] + repr(w.points(*w.head(x)[:2])).encode() for x in a + b])
                  for o, a, b in w.doors]
            ov = [(w.raw[o:o + 16], w.raw[t:t + 10 * a * b]) for i in range(w.n_ovl) for o in [w.o_ovl + 24 * i]
                  for a, b in [w.u('HH', o)] for t in [w.u('I', o + 16)[0]]]
            return dt, ov, w.tiles(), [[(i - w.n_wall) for i in g if i >= w.n_wall] for g in w.groups]
        if new.polys != list(polys) or rest(new) != rest(self):
            raise EditorError(tr('Die Kontrolle beim Schreiben ist fehlgeschlagen. Es wurde nichts verändert.'))
        return data
