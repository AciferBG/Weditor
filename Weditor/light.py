"""Lightmap: bestimmt, wie hell und in welcher Farbe Figuren beleuchtet sind. Gleiche Zellen wie die Searchmap. Ohne Qt.

Gemalt wird in voller Farbe, gespeichert immer mit 8 Bit und 256 Farben: 24-Bit-Lightmaps können das Spiel abstürzen lassen."""
import struct
from pathlib import Path

import numpy as np

from files import EditorError
from lang import tr
from search import SearchMap, load

COLOR, LIGHTEN, DARKEN = 'farbe', 'hell', 'dunkel'
OUTDOOR, DUNGEON = 255, 128


def quantize(a):
    """(Farbnummern, Palette mit höchstens 256 Farben). Bis 256 verschiedene Farben bleibt alles, wie es ist."""
    h, w = a.shape[:2]
    key = a.reshape(-1, 3).astype(np.uint32) @ np.array([65536, 256, 1], np.uint32)
    u, back, n = np.unique(key, return_inverse=True, return_counts=True)
    col = np.stack([u >> 16, u >> 8 & 255, u & 255], -1).astype(np.float32)
    if len(u) > 256:
        boxes = [np.arange(len(u))]
        cost = [_spread(col, n, boxes[0])]
        while len(boxes) < 256 and max(cost) > 0:       # immer den Kasten mit dem größten Fehler teilen
            i = int(np.argmax(cost))
            b = boxes[i]
            k = int(np.argmax(_var(col[b], n[b])))
            b = b[np.argsort(col[b, k], kind='stable')]
            c = np.cumsum(n[b])
            cut = min(len(b) - 1, max(1, int(np.searchsorted(c, c[-1] / 2)) + 1))
            boxes[i:i + 1] = [b[:cut], b[cut:]]
            cost[i:i + 1] = [_spread(col, n, b[:cut]), _spread(col, n, b[cut:])]
        pal = np.array([np.average(col[b], axis=0, weights=n[b]) for b in boxes], np.float32)
        for _ in range(6):                              # nachbessern: jede Farbe zur nächsten, dann neu mitteln
            idx = _nearest(col, pal)
            m = np.bincount(idx, n, len(pal))
            new = np.stack([np.bincount(idx, n * col[:, k], len(pal)) for k in range(3)], -1)
            pal[m > 0] = (new[m > 0] / m[m > 0, None])
        pal = np.unique(np.rint(pal), axis=0).astype(np.float32)
        idx = _nearest(col, pal)
    else:
        pal, idx = col, np.arange(len(u))
    order = np.argsort(pal @ np.array([299, 587, 114], np.float32), kind='stable')      # Palette von dunkel nach hell
    rank = np.empty(len(pal), np.uint8)
    rank[order] = np.arange(len(pal))
    return rank[idx][back.reshape(-1)].reshape(h, w), pal[order].astype(np.uint8)


def _var(c, n):
    m = np.average(c, axis=0, weights=n)
    return np.average((c - m) ** 2, axis=0, weights=n)


def _spread(col, n, b):
    return float(_var(col[b], n[b]).max() * n[b].sum()) if len(b) > 1 else 0.


def _nearest(col, pal):
    out = np.empty(len(col), np.int64)
    for i in range(0, len(col), 8192):
        c = col[i:i + 8192]
        out[i:i + 8192] = ((pal ** 2).sum(1) - 2 * c @ pal.T).argmin(1)
    return out


def blur(m, r):
    """Maske weichzeichnen; r = Breite des weichen Randes in Zellen."""
    if r < .3:
        return m
    k = np.arange(-int(np.ceil(r)), int(np.ceil(r)) + 1)
    k = np.exp(-(k / (r / 2)) ** 2 / 2)
    k = k / k.sum()
    n = len(k) // 2
    for ax in (0, 1):
        q = np.pad(m, [(n, n) if i == ax else (0, 0) for i in (0, 1)], 'edge')
        m = sum(f * np.take(q, np.arange(i, i + m.shape[ax]), ax) for i, f in enumerate(k))
    return m


class LightMap(SearchMap):
    suffix, palette = 'LM', None

    def __init__(self, size, path=None, fill=OUTDOOR):
        self.bits = 8
        super().__init__(size, path, fill)
        if self.saved is None:
            self.a = np.repeat(self.a[..., None], 3, -1)

    def read(self, path):
        bpp, a, _, pal = load(path)
        self.bits = bpp
        return (a if bpp == 24 else np.array(pal, np.uint8)[a]).astype(np.uint8), None

    def data(self, a=None):
        a = self.a if a is None else a
        idx, pal = quantize(a)
        h, w = idx.shape
        st = (w + 3) // 4 * 4
        rows = np.zeros((h, st), np.uint8)
        rows[:, :w] = idx[::-1]
        table = np.zeros((256, 4), np.uint8)
        table[:len(pal), :3] = pal[:, ::-1]
        out = struct.pack('<2sIHHI', b'BM', 1078 + st * h, 0, 0, 1078) + \
            struct.pack('<IiiHHIIiiII', 40, w, h, 1, 8, 0, st * h, 0, 0, 256, 256) + table.tobytes() + rows.tobytes()
        bpp, back, _, p = load(out, Path(self.path or 'LM.bmp').name)
        if bpp != 8 or np.abs(np.array(p, int)[back] - a.astype(int)).max() > 64 or len(pal) < 256 and \
                not np.array_equal(np.array(p, np.uint8)[back], pal[idx]):
            raise EditorError(tr('Die Kontrolle beim Schreiben ist fehlgeschlagen. Es wurde nichts verändert.'))
        return out

    # ------------------------------------------------ Malen
    def dab(self, a, b, size, soft):
        """Deckung (0 bis 1) eines Pinselstrichs von a nach b, in Zellen; ganze Zahlen sind Zellmitten."""
        h, w = self.a.shape[:2]
        y, x = np.mgrid[:h, :w].astype(np.float32)
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = dx * dx + dy * dy
        t = np.clip(((x - a[0]) * dx + (y - a[1]) * dy) / n, 0, 1) if n else 0
        d = np.hypot(a[0] + t * dx - x, a[1] + t * dy - y)
        r = size / 2
        if soft <= 0:
            return (d <= r + .05).astype(np.float32)
        inner = r * (1 - soft)
        v = np.clip((r + .5 - d) / (r + .5 - inner), 0, 1)
        return v * v * (3 - 2 * v)

    @staticmethod
    def mix(base, mask, mode, color, power):
        """base dort verändern, wo mask deckt. Aufhellen und Abdunkeln behalten den Farbton."""
        b = base.astype(np.float32)
        if mode == LIGHTEN:
            top = b.max(-1, keepdims=True)
            goal = np.where(top > 0, b * 255 / np.maximum(top, 1), 255)
        else:
            goal = np.zeros(3, np.float32) if mode == DARKEN else np.array(color, np.float32)
        return np.clip(np.rint(b + (goal - b) * (mask * power)[..., None]), 0, 255).astype(np.uint8)

    def area(self, c, r, spread=10):
        """Zusammenhängende Fläche ähnlicher Farbe um eine Zelle."""
        ok = (np.abs(self.a.astype(int) - self.a[r, c].astype(int)) <= spread).all(-1)
        h, w = ok.shape
        hit, todo = np.zeros((h, w), bool), [(c, r)]
        hit[r, c] = True
        while todo:
            c, r = todo.pop()
            for i, j in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                if 0 <= i < w and 0 <= j < h and ok[j, i] and not hit[j, i]:
                    hit[j, i] = True
                    todo.append((i, j))
        return hit
