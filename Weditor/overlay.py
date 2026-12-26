"""Tileraster und Prüfung, welche Tiles DLTCEP bei „Make overlay“ auslassen würde. Ohne Qt."""
import numpy as np

TILE = 64


def in_poly(pts, x, y):
    """Punkt-in-Polygon mit denselben Randregeln wie in DLTCEP; x und y dürfen Arrays sein."""
    hit = np.zeros(np.broadcast(x, y).shape, bool)
    x0, y0 = pts[-1]
    for x1, y1 in pts:
        if y0 != y1:
            cross = (y0 >= y) != (y1 >= y)
            hit ^= cross & (x1 - (y1 - y) * (x0 - x1) / (y0 - y1) >= x)
        x0, y0 = x1, y1
    return hit


def missed(pts, cols, rows):
    """Tiles (Spalte, Zeile), in denen das Polygon Fläche hat, die DLTCEP aber überspringt.

    DLTCEP nimmt ein Tile nur, wenn ein Polygonpunkt darin oder eine Ecke des Tiles im Polygon liegt."""
    if len(pts) < 3:
        return []
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    c0, c1 = max(0, min(xs) // TILE), min(cols - 1, max(xs) // TILE)
    r0, r1 = max(0, min(ys) // TILE), min(rows - 1, max(ys) // TILE)
    if c1 < c0 or r1 < r0:
        return []
    gx, gy = np.meshgrid(np.arange(c0, c1 + 2) * TILE, np.arange(r0, r1 + 2) * TILE)
    corner = in_poly(pts, gx, gy)
    took = corner[:-1, :-1] | corner[1:, :-1] | corner[:-1, 1:] | corner[1:, 1:]
    for x, y in pts:
        for c in {x // TILE, (x - 1) // TILE}:          # die Grenze zählt zu beiden Tiles
            for r in {y // TILE, (y - 1) // TILE}:
                if c0 <= c <= c1 and r0 <= r <= r1:
                    took[r - r0, c - c0] = True
    out = []
    for r, c in np.argwhere(~took):
        c, r = int(c) + c0, int(r) + r0
        px, py = np.meshgrid(np.arange(c * TILE, (c + 1) * TILE), np.arange(r * TILE, (r + 1) * TILE))
        if in_poly(pts, px, py).any():
            out.append((c, r))
    return out
