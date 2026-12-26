"""Heightmap: verschiebt die Figur im Fußkreis um -7 bis +7 Pixel. Gleiche Zellen wie die Searchmap. Ohne Qt.

Umrechnung wie in GemRB: Grauwert * 14 / 255 - 7."""
import numpy as np

from search import SearchMap, load

GREY = [0, 8, 54, 63, 82, 98, 128, 136, 148, 164, 186, 197, 218, 239, 32, 255]     # Palette des Spiels, nicht sortiert
OFFSET = [g * 14 // 255 - 7 for g in GREY]
ZERO = 6
CHOICES = [15, 13, 12, 10, 9, 8, ZERO, 5, 4, 3, 2, 0]       # je Höhe eine Farbe; 14 liest DLTCEP anders als es sie schreibt


def pick(i):
    """Die wählbare Farbe, die i am nächsten kommt."""
    return min(CHOICES, key=lambda c: abs(OFFSET[c] - OFFSET[i]))


class HeightMap(SearchMap):
    suffix, palette = 'HT', [(g, g, g) if g != 54 else (54, 57, 57) for g in GREY]      # so in allen Dateien

    @staticmethod
    def read(path):
        bpp, a, raw, pal = load(path)
        if bpp == 4 and pal == HeightMap.palette:
            return a, raw
        grey = a.mean(-1) if bpp == 24 else np.array(pal).mean(-1)[a]       # fremde Palette: nächster Grauton
        return np.abs(grey[..., None] - np.array(GREY)).argmin(-1).astype(np.uint8), None
