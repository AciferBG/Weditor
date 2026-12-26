"""Karte aus TIS und PVRZ zusammensetzen, alles im Speicher. Ohne Qt."""
import os
import struct
import zlib
from pathlib import Path

import numpy as np

from files import EditorError
from lang import tr

SKIP = {'.git', 'node_modules', '__pycache__'}


def walk(root, limit=60000):
    n = 0
    for d, subs, names in os.walk(root):
        subs[:] = [s for s in subs if s.lower() not in SKIP and 'backup' not in s.lower()]
        for f in names:
            yield f, d
        n += len(names)
        if n > limit or len(Path(d).parts) - len(Path(root).parts) > 6:
            subs[:] = [] if n <= limit else subs
        if n > limit:
            return


def roots(path):
    """Ordner der WED, dann bis zu drei Ebenen darüber, aber nie ein ganzes Spiel oder Laufwerk."""
    p = Path(path).resolve().parent
    out = [p]
    for q in list(p.parents)[:3]:
        if q == q.parent or q == Path.home() or (q / 'chitin.key').exists() or (q / 'CHITIN.KEY').exists():
            if (q / 'override').is_dir():
                out.append(q / 'override')
            break
        out.append(q)
    return out


def find(path, name, more=()):
    """Datei suchen, ohne auf Groß- und Kleinschreibung zu achten."""
    name = name.lower()
    for d in [Path(path).parent, *more]:
        try:
            for f in os.listdir(d):
                if f.lower() == name:
                    return Path(d) / f
        except OSError:
            pass
    for r in roots(path):
        for f, d in walk(r):
            if f.lower() == name:
                return Path(d) / f
    return None


def page_name(tis, page):
    s = Path(tis).stem
    return f'{s[0]}{s[2:]}{page:02d}.pvrz'


def decode_bc(data, w, h, kind):
    n = (w // 4) * (h // 4)
    size = 8 if kind == 'bc1' else 16
    if len(data) < n * size:
        raise EditorError(tr('Die Textur ist unvollständig.'))
    b = np.frombuffer(data, np.uint8, n * size).reshape(n, size)[:, size - 8:].copy()
    c = b[:, :4].view('<u2').astype(np.int32)
    rgb = np.stack([(c >> 11) & 31, (c >> 5) & 63, c & 31], -1)
    rgb = np.stack([(rgb[..., 0] * 527 + 23) >> 6, (rgb[..., 1] * 259 + 33) >> 6, (rgb[..., 2] * 527 + 23) >> 6], -1)
    a, z = rgb[:, 0], rgb[:, 1]
    pal = np.stack([a, z, (2 * a + z) // 3, (a + 2 * z) // 3], 1)
    if kind == 'bc1':
        three = c[:, 0] <= c[:, 1]
        pal[three, 2] = (a[three] + z[three]) // 2
        pal[three, 3] = 0
    bits = b[:, 4:].view('<u4')
    idx = (bits >> (2 * np.arange(16, dtype=np.uint32))) & 3
    px = pal.astype(np.uint8)[np.arange(n)[:, None], idx]
    return px.reshape(h // 4, w // 4, 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(h, w, 3)


def read_pvrz(path):
    raw = Path(path).read_bytes()
    try:
        d = raw if raw[:3] == b'PVR' else zlib.decompress(raw[4:])
        f = struct.unpack_from('<13I', d, 0)
    except (zlib.error, struct.error):
        raise EditorError(tr('{} ist beschädigt.', Path(path).name)) from None
    kind = {7: 'bc1', 9: 'bc3', 11: 'bc3'}.get(f[2])      # Farbteil von DXT3 und DXT5 ist gleich aufgebaut
    if f[0] != 0x03525650 or not kind:
        raise EditorError(tr('{}: Dieses Texturformat ({}) kennt der Editor nicht.', Path(path).name, f[2]))
    return decode_bc(d[52 + f[12]:], f[7], f[6], kind)


def load_map(wed, tis):
    """(Bild als Array H x B x 3, Liste fehlender Dateien)"""
    raw = Path(tis).read_bytes()
    if raw[:4] == b'TIS ':
        n, size, start = struct.unpack_from('<III', raw, 8)
    else:                           # alte TIS ohne Kopf
        n, size, start = len(raw) // 5120, 5120, 0
    if size not in (12, 5120):
        raise EditorError(tr('{}: Unbekannte Kachelgröße {}.', Path(tis).name, size))
    W, H = wed.size
    img = np.zeros((H, W, 3), np.uint8)
    pages, missing, bad = {}, [], 0
    for i, t in enumerate(wed.tiles()):
        y, x = i // wed.w * 64, i % wed.w * 64
        o = start + size * t
        if t >= n or o + size > len(raw):
            bad += 1
            continue
        if size == 5120:
            pal = np.frombuffer(raw, np.uint8, 1024, o).reshape(256, 4)[:, 2::-1]
            img[y:y + 64, x:x + 64] = pal[np.frombuffer(raw, np.uint8, 4096, o + 1024)].reshape(64, 64, 3)
            continue
        pg, px, py = struct.unpack_from('<iII', raw, o)
        if pg < 0:
            continue
        if pg not in pages:
            name = page_name(tis, pg)
            f = find(tis, name)
            pages[pg] = read_pvrz(f) if f else None
            if not f:
                missing.append(name)
        if pages[pg] is not None:
            tile = pages[pg][py:py + 64, px:px + 64]
            img[y:y + tile.shape[0], x:x + tile.shape[1]] = tile
    if bad:
        missing.append(tr('{} Kacheln in {}', bad, Path(tis).name))
    return img, missing
