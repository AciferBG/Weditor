"""Searchmap: 4-Bit-BMP lesen, bemalen, schreiben. Eine Zelle deckt 16 x 12 Pixel der Area ab. Ohne Qt."""
import struct
from pathlib import Path

import numpy as np

from files import EditorError
from lang import tr
from tiles import walk, roots

CW, CH = 16, 12
PALETTE = [(0, 0, 0), (128, 0, 0), (0, 128, 0), (128, 128, 0), (0, 0, 128), (128, 0, 128), (0, 128, 128), (192, 192, 192),
           (128, 128, 128), (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255)]
# Name nach DLTCEP, begehbar, Sicht frei. 14 ist entgegen der IESDP begehbar (Autor, GemRB terrain.2da)
KINDS = [('Solid obstacle', 0, 0), ('Sand', 1, 1), ('Wood 2', 1, 1), ('Wood 3', 1, 1), ('Stone 1', 1, 1), ('Soft surface', 1, 1),
         ('Shallow water', 1, 1), ('Stone 2', 1, 1), ('Light obstacle', 0, 1), ('Wood 1', 1, 1), ('Side wall', 0, 0), ('Snow', 1, 1),
         ('Deep water', 0, 1), ('Roof', 0, 0), ('Worldmap Exit', 1, 1), ('Grass', 1, 1)]
SOUND = ['', 'WAL_04', 'WAL_MT', 'WAL_02', 'WAL_05', 'WAL_06', 'WAL_01', 'WAL_03', '', 'WAL_02', '', 'WAL_01', '', '', '', 'WAL_04']
NOTES = {2: 'normal', 3: 'knarrend', 4: 'mit Hall', 7: 'ohne Hall', 9: 'knarrend'}     # Schritte nach der IESDP


def cells(size):
    """Größe der Searchmap zu einer Area."""
    return (size[0] + CW - 1) // CW, (size[1] + CH - 1) // CH


def names(wed, suffix='SR'):
    """Mögliche Dateinamen: Die Nacht-WED benutzt die Karten der Area."""
    s = Path(wed).stem
    if suffix == 'LM':              # die Nacht hat eine eigene Lightmap
        return [f'{s[:-1]}LN.bmp' if len(s) > 6 and s[-1].lower() == 'n' else f'{s}LM.bmp']
    return [f'{s}{suffix}.bmp'] + ([f'{s[:-1]}{suffix}.bmp'] if s[-1:].lower() == 'n' else [])


def find_all(wed, suffix='SR'):
    """Alle passenden Dateien, die nächstgelegene zuerst."""
    for name in names(wed, suffix):
        out = []
        for r in roots(wed):
            for f, d in walk(r):
                p = Path(d) / f
                if f.lower() == name.lower() and p not in out:
                    out.append(p)
        if out:
            return out
    return []


def load(path, name=None):
    """(Bit je Pixel, Farbnummern oder bei 24 Bit RGB, Rohdaten, Palette). path: Datei oder ihr Inhalt."""
    b, path = path if isinstance(path, bytes) else None, Path(name or path)
    try:
        b = path.read_bytes() if b is None else b
    except OSError as e:
        raise EditorError(tr('{} lässt sich nicht lesen: {}', path.name, e.strerror)) from None
    try:
        if b[:2] != b'BM':
            raise EditorError(tr('{} ist keine BMP-Datei.', path.name))
        off, hs, w, h, _, bpp, comp, _, _, _, used = struct.unpack_from('<IIiiHHIIiiI', b, 10)
        if comp or bpp not in (4, 8, 24) or w <= 0 or not h:
            raise EditorError(tr('{}: Erwartet wird eine unkomprimierte BMP mit 4, 8 oder 24 Bit.', path.name))
        rows, st = abs(h), (w * bpp + 31) // 32 * 4
        a = np.frombuffer(b, np.uint8, rows * st, off).reshape(rows, st)
        n = 0 if bpp == 24 else min(used or 1 << bpp, 1 << bpp)
        pal = [tuple(b[14 + hs + 4 * i:14 + hs + 4 * i + 3][::-1]) for i in range(n)]
    except (struct.error, ValueError):
        raise EditorError(tr('{} ist beschädigt.', path.name)) from None
    if h > 0:
        a = a[::-1]
    if bpp == 4:
        a = np.stack([a >> 4, a & 15], -1).reshape(rows, -1)[:, :w]
    elif bpp == 8:
        a = a[:, :w]
    else:
        a = a[:, :3 * w].reshape(rows, w, 3)[:, :, ::-1]
    if pal and a.max() >= len(pal):
        raise EditorError(tr('{} ist beschädigt.', path.name))
    return bpp, a.copy(), b, pal


def pack(a, raw=None, palette=PALETTE):
    """BMP mit 4 Bit. Kopf, Palette und Füllbits einer vorhandenen Datei bleiben erhalten."""
    h, w = a.shape
    st = (w * 4 + 31) // 32 * 4
    if raw:
        out = bytearray(raw)
        off, up = struct.unpack_from('<I', raw, 10)[0], struct.unpack_from('<i', raw, 22)[0] > 0
        px = np.frombuffer(raw, np.uint8, st * h, off).reshape(h, st)
        old = np.stack([px >> 4, px & 15], -1).reshape(h, -1).copy()
    else:
        off, up = 118, True
        out = bytearray(struct.pack('<2sIHHI', b'BM', 118 + st * h, 0, 0, 118) +
                        struct.pack('<IiiHHIIiiII', 40, w, h, 1, 4, 0, st * h, 0, 0, 16, 16) +
                        b''.join(bytes((c[2], c[1], c[0], 0)) for c in palette) + bytes(st * h))
        old = np.zeros((h, st * 2), np.uint8)
    old[:, :w] = a[::-1] if up else a
    out[off:off + st * h] = (old[:, ::2] << 4 | old[:, 1::2]).tobytes()
    return bytes(out)


class SearchMap:
    suffix, palette = 'SR', PALETTE

    @staticmethod
    def read(path):
        """(Array mit 0..15, Rohdaten nur bei 4 Bit)"""
        bpp, a, raw, _ = load(path)
        if bpp == 4:
            return a, raw
        if bpp == 8:
            if a.max() > 15:
                raise EditorError(tr('{} benutzt mehr als die 16 Farben einer Searchmap.', Path(path).name))
            return a, None
        d = ((a.astype(int)[:, :, None] - np.array(PALETTE)) ** 2).sum(-1)
        if d.min(-1).max():
            raise EditorError(tr('{} enthält Farben, die es in der Palette der Searchmap nicht gibt.', Path(path).name))
        return d.argmin(-1).astype(np.uint8), None

    def __init__(self, size, path=None, fill=0):
        self.path, self.raw = path and Path(path), None
        if path and Path(path).exists():
            self.a, self.raw = self.read(path)
            self.saved = self.a.copy()
        else:
            w, h = cells(size)
            self.a = np.full((h, w), fill, np.uint8)
            self.saved = None
        self.want = cells(size)
        self.undo_stack, self.redo_stack, self.before = [], [], None
        self.over = np.zeros(self.a.shape[:2], bool)        # Zellen, die über den Polygonen liegen, weil später gemalt
        self.track, self.log = False, None

    @property
    def dirty(self):
        return self.saved is None or not np.array_equal(self.a, self.saved)

    @property
    def misfit(self):
        """Um eine oder zwei Zellen zu klein oder zu groß ist üblich und stört nicht."""
        h, w = self.a.shape[:2]
        return abs(w - self.want[0]) > 2 or abs(h - self.want[1]) > 2

    def data(self, a=None):
        a = self.a if a is None else a
        out = pack(a, self.raw, self.palette)
        off = struct.unpack_from('<I', out, 10)[0]
        h, w = a.shape
        st = (w * 4 + 31) // 32 * 4
        px = np.frombuffer(out, np.uint8, st * h, off).reshape(h, st)
        back = np.stack([px >> 4, px & 15], -1).reshape(h, -1)[:, :w]
        if not np.array_equal(back[::-1] if struct.unpack_from('<i', out, 22)[0] > 0 else back, a):
            raise EditorError(tr('Die Kontrolle beim Schreiben ist fehlgeschlagen. Es wurde nichts verändert.'))
        return out

    # ------------------------------------------------ Ändern
    def begin(self):
        if self.before is None:
            self.before = self.a.copy(), self.over.copy()

    def commit(self):
        b, self.before = self.before, None
        if b is None or np.array_equal(b[0], self.a) and np.array_equal(b[1], self.over):
            return False
        self.undo_stack.append(b)
        del self.undo_stack[:-200]
        self.redo_stack.clear()
        if self.log:
            self.log()
        return True

    def cancel(self):
        if self.before is not None:
            (self.a, self.over), self.before = self.before, None

    def undo(self, back=True):
        a, b = (self.undo_stack, self.redo_stack) if back else (self.redo_stack, self.undo_stack)
        if not a:
            return False
        b.append((self.a, self.over))
        self.a, self.over = a.pop()
        return True

    def cell(self, x, y):
        """Zelle zu einem Kartenpunkt oder None."""
        c, r = int(x // CW), int(y // CH)
        return (c, r) if 0 <= c < self.a.shape[1] and 0 <= r < self.a.shape[0] else None

    @staticmethod
    def brush(n):
        """Zellen eines runden Pinsels mit n Zellen Durchmesser, bezogen auf die Mitte."""
        m, k = (n - 1) / 2, (n - 1) // 2
        return [(i - k, j - k) for j in range(n) for i in range(n)
                if n < 3 or (i - m) ** 2 + (j - m) ** 2 <= (n / 2) ** 2]

    def stroke(self, a, b, n, color):
        """Pinselstrich von Zelle a nach b."""
        h, w = self.a.shape
        k = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
        dots = self.brush(n)
        for t in range(k + 1):
            c, r = round(a[0] + (b[0] - a[0]) * t / k), round(a[1] + (b[1] - a[1]) * t / k)
            for i, j in dots:
                if 0 <= c + i < w and 0 <= r + j < h:
                    self.a[r + j, c + i] = color
                    if self.track:
                        self.over[r + j, c + i] = True

    def inside(self, pts):
        """Zellen, deren Mitte im Polygon liegt."""
        h, w = self.a.shape[:2]
        cx, cy = np.meshgrid(np.arange(w) * CW + CW / 2, np.arange(h) * CH + CH / 2)
        m = np.zeros((h, w), bool)
        x1, y1 = pts[-1]
        for x2, y2 in pts:
            if y1 != y2:
                m ^= ((y1 > cy) != (y2 > cy)) & (cx < (x2 - x1) * (cy - y1) / (y2 - y1) + x1)
            x1, y1 = x2, y2
        return m

    def flood(self, c, r, color, seen=None):
        """Zusammenhängende Fläche füllen, so wie sie zu sehen ist (seen). Diagonale Lücken gelten als dicht."""
        seen = (self.a if seen is None else seen).copy()
        old = seen[r, c]
        h, w = seen.shape
        hit, todo = np.zeros((h, w), bool), [(c, r)]
        hit[r, c] = True
        while todo:
            c, r = todo.pop()
            for i, j in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                if 0 <= i < w and 0 <= j < h and seen[j, i] == old and not hit[j, i]:
                    hit[j, i] = True
                    todo.append((i, j))
        if old != color:
            self.a[hit] = color
            if self.track:
                self.over[hit] = True
