"""Sprache der Oberfläche. Schlüssel ist der deutsche Text; {} steht für eingesetzte Werte."""
LANGS = {'de': 'Deutsch', 'en': 'English'}
now = 'de'

EN = {
    # wed, tiles, search
    '{} ist keine WED V1.3.': '{} is not a WED V1.3 file.',
    '{} hat keine Kartengröße.': '{} has no map size.',
    '{}: Tür- und Wandpolygone überschneiden sich. Diese WED kann der Editor nicht sicher ändern.':
        '{}: Door and wall polygons overlap. The editor cannot change this WED safely.',
    'Zu viele Polygone für das WED-Format.': 'Too many polygons for the WED format.',
    '{}: Abschnitte der WED überschneiden sich. Der Editor ändert sie deshalb nicht.':
        '{}: Sections of this WED overlap, so the editor will not change it.',
    'Die Kontrolle beim Schreiben ist fehlgeschlagen. Es wurde nichts verändert.':
        'The check before writing failed. Nothing was changed.',
    '{} lässt sich nicht lesen: {}': '{} cannot be read: {}',
    '{} ist beschädigt: Ein Verweis zeigt hinter das Dateiende.': '{} is damaged: an offset points past the end of the file.',
    '{}: Die Kacheltabelle ist unvollständig.': '{}: The tile table is incomplete.',
    'Polygon {} liegt außerhalb der Karte.': 'Polygon {} lies outside the map.',
    'Die Textur ist unvollständig.': 'The texture is incomplete.',
    '{}: Dieses Texturformat ({}) kennt der Editor nicht.': '{}: The editor does not know this texture format ({}).',
    '{}: Unbekannte Kachelgröße {}.': '{}: Unknown tile size {}.',
    '{} Kacheln in {}': '{} tiles in {}',
    '{} ist beschädigt.': '{} is damaged.',
    'Sand': 'Sand', 
    '{} enthält Farben, die es in der Palette der Searchmap nicht gibt.': '{} contains colours that are not in the search map palette.',
    '{} ist keine BMP-Datei.': '{} is not a BMP file.',
    '{}: Erwartet wird eine unkomprimierte BMP mit 4, 8 oder 24 Bit.': '{}: Expected an uncompressed BMP with 4, 8 or 24 bits.',
    '{} benutzt mehr als die 16 Farben einer Searchmap.': '{} uses more than the 16 colours of a search map.',
    # model, paint, canvas
    'Bei Hovering sind Punkt 1 und 2 die Baseline. Sie lassen sich verschieben, aber nicht löschen.':
        'For hovering walls, points 1 and 2 are the baseline. They can be moved but not deleted.',
    'Ein Polygon braucht mindestens drei Punkte. Zum Löschen des ganzen Polygons zuerst Esc drücken.':
        'A polygon needs at least three points. To delete the whole polygon, press Esc first.',
    'Ein Polygon braucht mindestens drei Punkte.': 'A polygon needs at least three points.',
    'Das Polygon ist kleiner als eine Zelle. Dafür eignet sich der Pinsel.': 'The polygon is smaller than one cell. Use the brush instead.',
    'WED öffnen (Strg+O) oder hier hineinziehen.': 'Open a WED (Ctrl+O) or drop one here.',
    # Flags
    'Baseline an: Verdeckt nur, was hinter der roten Linie steht. Ohne Haken verdeckt die Wand immer. (B)':
        'Baseline on: covers only what stands behind the red line. If unchecked, the wall always covers. (B)',
    'Verdecktes bleibt halb sichtbar': 'Covered parts stay half visible',
    'Schwebend: Punkt 1 und 2 sind nur die Baseline und gehören nicht zur Fläche':
        'Hovering: points 1 and 2 are only the baseline and not part of the area',
    'Verdeckt auch Area-Animationen': 'Also covers area animations',
    # Menüs
    'Datei': 'File', 'Öffnen …': 'Open …', 'Zuletzt geöffnet': 'Recent files', 'Speichern': 'Save', 'Neu einlesen': 'Reload',
    'TIS auswählen …': 'Choose TIS …', 'Sicherungen öffnen': 'Open backups', 'Beenden': 'Quit', 'Bearbeiten': 'Edit',
    'Rückgängig': 'Undo', 'Wiederholen': 'Redo', 'Kopieren': 'Copy', 'Einfügen': 'Paste', 'Horizontal spiegeln': 'Mirror horizontally',
    'Vertikal spiegeln': 'Mirror vertically', 'Shade wall umschalten': 'Toggle shade wall', 'Alles auswählen': 'Select all',
    'Löschen\tEntf': 'Delete\tDel', 'Ansicht': 'View', 'Polygone': 'Polygons', 'Alle Polygone zeigen oder verbergen': 'Show or hide all polygons',
    'Nummern': 'Numbers', 'Nummern zeigen oder verbergen': 'Show or hide numbers', 'Testfigur': 'Test figure',
    'Figur an der Maus zeigt, was verdeckt wird': 'A figure at the mouse shows what gets covered',
    'Searchmap': 'Search map',
    'Searchmap einblenden': 'Show search map', 'Searchmap durchscheinend über die Karte legen': 'Lay the search map over the area, see-through',
    'Einpassen': 'Fit', 'Größer': 'Zoom in', 'Kleiner': 'Zoom out',
    'Zwischen Wallgroups und Searchmap wechseln': 'Switch between wall groups and search map', 'Searchmap bemalen': 'Paint search map',
    'Pinsel': 'Brush', 'Malen. Umschalt + Klick zieht eine gerade Linie': 'Paint. Shift + click draws a straight line',
    'Füllen': 'Fill', 'Zusammenhängende Fläche füllen': 'Fill a connected area',
    'Andere Searchmap öffnen …': 'Open another search map …', 'Neue Searchmap anlegen …': 'Create new search map …',
    'Werkzeuge': 'Tools', 'Auswählen': 'Select', 'Auswählen und verschieben': 'Select and move', 'Zeichnen': 'Draw',
    'Neues Polygon zeichnen': 'Draw a new polygon', 'Wallgroups': 'Wall groups',
    'Hilfe': 'Help', 'Anleitung': 'Manual', 'Über Weditor': 'About Weditor',
    'Weditor {}\n© 2026 Acifer\nEntwickelt mit Hilfe von Claude (Anthropic).\n\n'
    'Freie Software unter der MIT-Lizenz, siehe LICENSE.txt. Ohne jede Gewähr.\n\n'
    'Benutzt PySide6/Qt (LGPLv3) und numpy (BSD).\n'
    'Dank an die IESDP, Near Infinity und GemRB für ihr Wissen über die Dateiformate.':
        'Weditor {}\n© 2026 Acifer\nDeveloped with the help of Claude (Anthropic).\n\n'
        'Free software under the MIT License, see LICENSE.txt. No warranty of any kind.\n\n'
        'Uses PySide6/Qt (LGPLv3) and numpy (BSD).\n'
        'Thanks to the IESDP, Near Infinity and GemRB for their knowledge of the file formats.',
    # Tileraster, Overlay-Prüfung, Heightmap
    'Karten': 'Maps', 'Tileraster': 'Tile grid', 'Raster der 64 × 64 Pixel großen Tiles': 'Grid of the 64 × 64 pixel tiles',
    'Overlay-Prüfung': 'Overlay check',
    'Umrandet beim gewählten Polygon die Tiles, die DLTCEP bei „Make overlay“ auslassen würde':
        'Outlines the tiles of the selected polygon that DLTCEP would skip with “Make overlay”',
    'Overlay-Prüfung: Von DLTCEP ausgelassene Tiles: {}. Dort einen Punkt auf die Kante setzen.':
        'Overlay check: tiles skipped by DLTCEP: {}. Add a point on the edge there.',
    'Overlay-Prüfung: DLTCEP erfasst alle Tiles.': 'Overlay check: DLTCEP covers all tiles.',
    'Heightmap': 'Height map', 'Heightmap bemalen': 'Paint height map',
    'Zwischen Wallgroups und Heightmap wechseln': 'Switch between wall groups and height map',
    'Andere Heightmap öffnen …': 'Open another height map …', 'Neue Heightmap anlegen …': 'Create new height map …',
    'Höhe der Figur': 'Height of the figure', '{} Pixel': '{} pixels', '0   genau im Kreis': '0   exactly in the circle',
    'Farbe {} der Heightmap': 'Colour {} of the height map', 'Alles auf 0': 'Set everything to 0',
    'Die ganze Karte neutral füllen: Die Figur steht überall genau im Kreis.':
        'Fill the whole map with the neutral value: the figure stands exactly in the circle everywhere.',
    'Orange hebt die Figur, Blau senkt sie. Der Fußkreis bleibt stehen.': 'Orange raises the figure, blue lowers it. The foot circle stays.',
    # Polygone auf den Karten, Miniatur, Weiß füllen
    'Gezeichnete Polygone wählen, verschieben, umfärben': 'Select, move and recolour drawn polygons',
    'Umriss klicken, Doppelklick schließt, dann die Farbe wählen': 'Click an outline, double-click closes it, then choose the colour',
    'Miniatur der Karte': 'Map overview',
    'Kleine Übersicht unten links. Klick darin springt dorthin': 'Small overview at the bottom left. Click in it to jump there',
    'Weiß füllen': 'Fill white', 'Weiß füllen\tW': 'Fill white\tW',
    'Gewähltes Polygon weiß gefüllt zeigen, nur Anzeige': 'Show the selected polygon filled with white, display only',
    'nicht begehbar': 'not walkable', 'normal': 'normal', 'knarrend': 'creaking', 'mit Hall': 'echoey', 'ohne Hall': 'no echo',
    'Farbe des Polygons': 'Colour of the polygon', 'Farbe zuweisen': 'Assign colour',
    'Polygon wählen, dann rechts die Farbe. Punkte, Kanten und Flächen lassen sich ziehen. Beim Speichern gehen die Polygone in der Karte auf.':
        'Select a polygon, then its colour on the right. Points, edges and areas can be dragged. Saving merges the polygons into the map.',
    'Umriss Punkt für Punkt klicken. Danach fragt der Weditor nach der Farbe.':
        'Click the outline point by point. Weditor then asks for the colour.',
    # Area-Liste, Lightmap, Vorschau
    'Areas': 'Areas',
    'Einzelne Datei öffnen …': 'Open single file …',
    'Einzelne Datei …': 'Single file …',
    'Eine WED über das Fenster von Windows wählen': 'Choose a WED with the Windows file dialog',
    'Area': 'Area',
    'Anderer Ordner …': 'Other folder …',
    'Nur ohne Wallgroups': 'Only without wall groups',
    'Öffnen': 'Open',
    'Ordner der Mod': 'Mod folder',
    'Suchen': 'Search',
    'Braucht keine': 'Needs none',
    'Ordner': 'Folder',
    '{} Areas, davon {} noch ohne Wallgroups': '{} areas, {} of them still without wall groups',
    'In diesem Ordner liegt keine WED.': 'There is no WED in this folder.',
    'Anhaken, wenn diese Area keine Wallgroups braucht': 'Check this if the area does not need wall groups',
    'Alle Areas der Mod mit der Anzahl ihrer Wallgroups': 'All areas of the mod with their number of wall groups',
    'Figur beleuchten': 'Light the figure',
    'Die Testfigur bekommt Licht und Farbe aus der Lightmap':
        'The test figure takes light and colour from the light map',
    'Vorschau': 'Preview',
    'Nur Area und Testfigur, beleuchtet wie im Spiel. U oder Esc beendet die Vorschau':
        'Only the area and the test figure, lit as in the game. U or Esc ends the preview',
    'Lightmap': 'Light map',
    'Zwischen Wallgroups und Lightmap wechseln': 'Switch between wall groups and light map',
    'Lightmap bemalen': 'Paint light map',
    'Andere Lightmap öffnen …': 'Open another light map …',
    'Neue Lightmap anlegen …': 'Create new light map …',
    'Neue Lightmap': 'New light map',
    'Wie weich der Rand ausläuft. Auch mit Strg + Mausrad':
        'How softly the edge fades out. Also with Ctrl + mouse wheel',
    'Wie stark ein Pinselstrich wirkt. Mehrere Striche verstärken sich':
        'How strongly one stroke works. Several strokes add up',
    'Farbe wählen': 'Choose colour',
    'Helligkeit der gewählten Farbe, der Farbton bleibt': 'Brightness of the chosen colour, the hue stays',
    'Nur für die Anzeige. Bei 0 % ist die Lightmap unsichtbar': 'Display only. At 0 % the light map is invisible',
    'Weicher Rand: {} %': 'Soft edge: {} %',
    'Stärke: {} %': 'Strength: {} %',
    'Helligkeit: {}': 'Brightness: {}',
    'RGB {}, {}, {}     Zelle {}, {}     ': 'RGB {}, {}, {}     Cell {}, {}     ',
    'Farbe auftragen': 'Apply colour',
    'Die gewählte Farbe auftragen': 'Apply the chosen colour',
    'Aufhellen': 'Lighten',
    'Heller machen, der Farbton bleibt': 'Make it lighter, the hue stays',
    'Abdunkeln': 'Darken',
    'Dunkler machen, der Farbton bleibt': 'Make it darker, the hue stays',
    'Rechtsklick nimmt die Farbe aus der Lightmap auf, Alt + Rechtsklick aus der Area.':
        'Right-click picks a colour from the light map, Alt + right-click from the area.',
    'Ganze Karte füllen': 'Fill the whole map',
    'Outdoor (255)': 'Outdoor (255)',
    'Dungeon (128)': 'Dungeon (128)',
    'Lightmap sichtbar: {} %': 'Light map visible: {} %',
    'Vorschau: Die Maus führt die Figur, ziehen bewegt die Karte. U oder Esc: beenden.':
        'Preview: the mouse leads the figure, dragging moves the map. U or Esc: end.',
    'Zu dieser Area gibt es keine Lightmap. Die Figur wird deshalb nicht beleuchtet.':
        'This area has no light map, so the figure is not lit.',
    ', {} Bit. Speichern macht daraus 8 Bit': ', {} bit. Saving turns it into 8 bit',
    'Umschalt + Mausrad: Pinselgröße. Strg + Mausrad: weicher Rand. Rechtsklick: Farbe aufnehmen, mit Alt aus der Area.':
        'Shift + wheel: brush size. Ctrl + wheel: soft edge. Right-click: pick colour, with Alt from the area.',
    'Klick füllt die Fläche mit ähnlicher Farbe. Rechtsklick: Farbe aufnehmen, mit Alt aus der Area.':
        'Click fills the area of similar colour. Right-click: pick colour, with Alt from the area.',
    'Umriss klicken. Er wird sofort gefüllt, mit so weichem Rand wie beim Pinsel. Esc: zurück zum Pinsel.':
        'Click an outline. It is filled at once, with the same soft edge as the brush. Esc: back to the brush.',
    'Licht {}, {}, {}     ': 'Light {}, {}, {}     ',
    # Seitenleiste
    'Alle Flags als Zahl, 0 bis 255': 'All flags as a number, 0 to 255', 'Flags als Zahl': 'Flags as number',
    'Haken: sichtbar. Doppelklick: hinzoomen.': 'Checked: visible. Double-click: zoom to it.',
    'Alle zeigen': 'Show all', 'Alle verbergen': 'Hide all', 'Nur Auswahl': 'Only selected',
    'Auch mit Umschalt + Mausrad': 'Also with Shift + mouse wheel', 'Farbe': 'Colour',
    'Rötliche Einträge sind nicht begehbar.': 'Reddish entries cannot be walked on.',
    'Begehbar': 'Walkable', 'Nicht begehbar': 'Not walkable', ', Sicht frei': ', see-through', ', sperrt die Sicht': ', blocks sight',
    ', Schrittgeräusch {}': ', walking sound {}',
    'Pinsel: 1 Zelle': 'Brush: 1 cell', 'Pinsel: {} Zellen': 'Brush: {} cells', 'Deckkraft: {} %': 'Opacity: {} %',
    'Alle Polygone ({})': 'All polygons ({})', '{}   {} Punkte': '{}   {} points', '{} Polygone': '{} polygons',
    'Kein Polygon gewählt': 'No polygon selected', 'Punkt {}': 'Point {}', '{} Punkte': '{} points', 'Kein Punkt gewählt': 'No point selected',
    'verschieden': 'mixed', 'Auch in {} speichern': 'Also save to {}',
    'Die Wandpolygone beider Dateien sind gleich.': 'Both files have the same wall polygons.',
    'Achtung: {} hat bisher andere Wandpolygone. Mit Haken werden sie ersetzt.':
        'Careful: {} currently has different wall polygons. If checked, they will be replaced.',
    '{}, {} × {} Zellen': '{}, {} × {} cells', ', noch nicht gespeichert': ', not saved yet',
    '. Achtung: Dieselbe Datei liegt auch in „{}“. Gespeichert wird nur die in „{}“.':
        '. Careful: the same file also exists in “{}”. Only the one in “{}” will be saved.',
    # Fragen und Meldungen
    '{} wurde weder neben der WED noch im Mod-Ordner gefunden.': '{} was found neither next to the WED nor in the mod folder.',
    'BMP auswählen': 'Choose BMP', 'Neu anlegen': 'Create new', 'Abbrechen': 'Cancel', 'Verwerfen': 'Discard',
    'Änderungen an {} speichern?': 'Save changes to {}?', '{} öffnen': 'Open {}',
    'Neue Searchmap': 'New search map', 'Womit soll die Karte gefüllt sein?': 'What should the map be filled with?',
    'Schwarz (Hindernis)': 'Black (obstacle)', 'Weiß (begehbar)': 'White (walkable)', 'WED öffnen': 'Open WED',
    'TIS zu dieser WED': 'TIS for this WED', 'Ungespeicherte Änderungen': 'Unsaved changes',
    ' Ein noch offenes Polygon geht dabei verloren.': ' A polygon that is still open will be lost.', ' und ': ' and ',
    'Fehler im Weditor': 'Error in Weditor',
    '{}\n\nDeine Dateien sind unverändert, solange du nicht speicherst. Einzelheiten stehen in\n{}':
        '{}\n\nYour files stay unchanged as long as you do not save. For details see\n{}',
    'Karte': 'Map', '{} hat {} × {} Zellen, zur Area gehören {} × {}. Ist das die richtige Datei?':
        '{} has {} × {} cells, but this area needs {} × {}. Is this the right file?',
    'Das Polygon ist noch offen. Mit Enter schließen oder mit Esc verwerfen.': 'The polygon is still open. Close it with Enter or discard it with Esc.',
    'Gespeichert: ': 'Saved: ', 'Erst das offene Polygon schließen (Enter) oder verwerfen (Esc).': 'First close the open polygon (Enter) or discard it (Esc).',
    '{} gibt es schon. Beim Speichern würde sie ersetzt.': '{} already exists. Saving would replace it.', 'Trotzdem neu anlegen': 'Create anyway',
    'Die Kacheldatei {}.TIS wurde weder neben der WED noch im Mod-Ordner gefunden. Ohne sie bleibt der Hintergrund leer.':
        'The tileset {}.TIS was found neither next to the WED nor in the mod folder. Without it the background stays empty.',
    'TIS auswählen': 'Choose TIS', 'Ohne Karte weiter': 'Continue without map', 'Die Karte lässt sich nicht lesen: {}': 'The map cannot be read: {}',
    'Diese Dateien fehlen, ihre Kacheln bleiben schwarz:\n\n': 'These files are missing, their tiles stay black:\n\n',
    'Einstellungen nicht gespeichert: {}': 'Settings not saved: {}', 'Keine Änderungen': 'No changes',
    'Die Kartengröße in der Datei hat sich geändert. Bitte neu einlesen (F5).': 'The map size in the file has changed. Please reload (F5).',
    'Nicht oder nicht vollständig gespeichert: {}': 'Not saved, or not completely: {}',
    '{} Polygone kopiert': '{} polygons copied', 'Polygon kopiert': 'Polygon copied',
    'In der Zwischenablage liegt kein Polygon.': 'There is no polygon in the clipboard.',
    '{} wurde seit dem Öffnen von einem anderen Programm geändert. Diese Änderungen gehen beim Speichern verloren.':
        '{} was changed by another program since you opened it. Saving will discard those changes.',
    '{} wurde seit dem Öffnen von einem anderen Programm geändert. Der Editor ersetzt darin nur die Wandpolygone, alles andere bleibt wie in der neuen Datei.':
        '{} was changed by another program since you opened it. The editor replaces only the wall polygons, everything else stays as in the new file.',
    'Trotzdem speichern': 'Save anyway',
    # Rechtsklick
    'Kopieren\tStrg+C': 'Copy\tCtrl+C', 'Hier einfügen\tStrg+V': 'Paste here\tCtrl+V', 'Horizontal spiegeln\tM': 'Mirror horizontally\tM',
    'Vertikal spiegeln\tUmschalt+M': 'Mirror vertically\tShift+M', 'Polygon schließen\tDoppelklick': 'Close polygon\tDouble-click',
    'Letzten Punkt entfernen\tRück': 'Remove last point\tBackspace', 'Verwerfen\tEsc': 'Discard\tEsc',
    'Diese Kante als Baseline setzen': 'Set this edge as baseline', 'Punkte löschen': 'Delete points', 'Punkt löschen': 'Delete point',
    'Polygone löschen': 'Delete polygons', 'Polygon löschen': 'Delete polygon', '\tEntf': '\tDel',
    # Statuszeile
    '{} Punkte. Doppelklick, Enter oder Klick auf den ersten Punkt schließt, Rück nimmt den letzten zurück.':
        '{} points. Double-click, Enter or a click on the first point closes it, Backspace removes the last one.',
    'Punkte setzen. Die ersten beiden bilden die Baseline.': 'Place points. The first two form the baseline.',
    'Leertaste und linke Maustaste: Karte bewegen. N: neues Polygon.': 'Space and left mouse button: move the map. N: new polygon.',
    'Pfeiltasten: 1 Pixel, mit Umschalt 10. Tab: nächster Punkt. Klick auf eine Kante: neuer Punkt.':
        'Arrow keys: 1 pixel, with Shift 10. Tab: next point. Click on an edge: new point.',
    '{}     Zelle {}, {}     ': '{}     Cell {}, {}     ',
    'Tile {} (Spalte {}, Zeile {})     ': 'Tile {} (column {}, row {})     ',
    'Umschalt + Klick: gerade Linie. Umschalt + Mausrad: Pinselgröße. Rechtsklick: Farbe aufnehmen.':
        'Shift + click: straight line. Shift + wheel: brush size. Right-click: pick colour.',
    'Klick füllt die zusammenhängende Fläche. Rechtsklick: Farbe aufnehmen.': 'Click fills the connected area. Right-click: pick colour.',
}


def tr(text, *values):
    t = EN.get(text, text) if now == 'en' else text
    return t.format(*values) if values else t


def choose(code):
    global now
    now = code if code in LANGS else 'en'
