"""Testfigur aus einer BAM V1 (figur.bam im Programmordner). Ohne Qt."""
import struct
import zlib
from pathlib import Path

import numpy as np

FILE = Path(__file__).resolve().with_name('figur.bam')


def load(path=FILE):
    """(Bilder als (RGBA-Array, Mitte x, Mitte y), Reihenfolge der ersten Sequenz) oder None, wenn die Datei fehlt oder nicht passt."""
    try:
        b = Path(path).read_bytes()
        if b[:4] == b'BAMC':
            b = zlib.decompress(b[12:])
        if b[:8] != b'BAM V1  ':
            return None
        nf, nc, key, fo, po, lo = struct.unpack_from('<HBBIII', b, 8)
        pal = np.frombuffer(b, np.uint8, 1024, po).reshape(256, 4)[:, [2, 1, 0, 3]].copy()
        pal[:, 3] = 255
        pal[key, 3] = 0
        out = []
        for i in range(nf):
            w, h, cx, cy, o = struct.unpack_from('<HHhhI', b, fo + 12 * i)
            raw, o, px = o >> 31, o & 0x7fffffff, bytearray()
            if raw:
                px += b[o:o + w * h]
            while len(px) < w * h:
                if b[o] == key:
                    px += bytes([key]) * (b[o + 1] + 1)
                    o += 1
                else:
                    px.append(b[o])
                o += 1
            out.append((pal[np.frombuffer(bytes(px[:w * h]), np.uint8).reshape(h, w)], cx, cy))
        n, first = struct.unpack_from('<HH', b, fo + 12 * nf)
        order = [i for i in struct.unpack_from(f'<{n}H', b, lo + 2 * first) if i < nf]
        return (out, order or list(range(nf))) if nc and out else None
    except (OSError, ValueError, IndexError, struct.error, zlib.error):
        return None


def lit(rgba, light):
    """Bild so einfärben, wie es die Lightmap an dieser Stelle verlangt: Farbe mal Licht."""
    a = rgba.copy()
    a[..., :3] = (rgba[..., :3].astype(np.uint16) * np.array(light, np.uint16) + 127) // 255
    return a
