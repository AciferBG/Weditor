# Weditor

> **A personal project.** I made Weditor for my own modding, and I don't know yet whether I will develop it any further. I still didn't want to keep it from the community, because there is a gap in the modding tools in this area.

A small, fast editor for the wall polygons, search maps, height maps and light maps of Infinity Engine areas. It is made for the Enhanced Editions of the Baldur's Gate series (BG:EE with Siege of Dragonspear, and BG2:EE), not for the classic versions. It has not been tested with Icewind Dale or Planescape: Torment.

![Wall polygons in Weditor](images/walls.webp)

## Features

- **Wall polygons (wall groups):** draw, move, copy, mirror and flag the wall polygons of an existing WED
- **Search map:** paint the `...SR.bmp` as a transparent layer over the area, with brush, polygons and flood fill
- **Height map:** paint the `...HT.bmp` with the same tools and see the effect on a test figure
- **Light map:** paint the `...LM.bmp` with a soft brush, lighten or darken, and pick colours from the light map or the area
- **Preview:** walk an animated figure through the area, lit by the light map
- **Area list:** see how many wall groups each area of your mod has before you open it
- **Reads PVRZ directly:** the map is built from TIS and PVRZ in memory, nothing gets unpacked. Palette-based TIS files work too
- **Zoom up to 6400 %**, with points that are always easy to grab
- **Overlay check** for areas that go through "Make overlay" in DLTCEP
- **Automatic backups** before every save
- **English and German** interface

## Installation

Weditor is written for Windows and needs [Python](https://www.python.org) 3.11 or newer.

1. Download the zip from the [latest release](https://github.com/AciferBG/Weditor/releases/latest) and unpack it.
2. Start `Weditor.bat` in the `Weditor` folder. The first start installs PySide6 and numpy.

You can also install them yourself and start the program directly. This is also the way to go on Linux:

```
pip install PySide6 numpy
cd Weditor
python wededitor.py
```

The language can be changed under **View > Sprache / Language**. By default, Weditor follows the language of your system.

## Quick start

1. Open a WED with <kbd>O</kbd>, or drop it onto the window or onto `Weditor.bat`.
2. Press <kbd>N</kbd> and click the outline of a wall. **The first two points form the baseline.**
3. Double-click to set the last point and close the polygon.
4. Tick the flags on the right, for example **Shade wall**.
5. Save with <kbd>Ctrl</kbd>+<kbd>S</kbd>.

The TIS and PVRZ files are looked up next to the WED and in the mod folder. If they are somewhere else, use **File > Choose TIS**.

## Keyboard shortcuts

### General

| Key | Action |
|---|---|
| <kbd>O</kbd> or <kbd>Ctrl</kbd>+<kbd>O</kbd> | Open: area list of the mod |
| <kbd>Ctrl</kbd>+<kbd>S</kbd> | Save |
| <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>O</kbd> | Open a single WED file |
| <kbd>F5</kbd> | Reload from disk |
| <kbd>Ctrl</kbd>+<kbd>Z</kbd> | Undo |
| <kbd>Ctrl</kbd>+<kbd>Y</kbd> or <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Z</kbd> | Redo |
| <kbd>F1</kbd> | Manual |

### View

| Key | Action |
|---|---|
| <kbd>F</kbd> | Fit the area to the window |
| <kbd>1</kbd> | 100 % |
| <kbd>+</kbd> / <kbd>-</kbd> | Zoom in / out |
| <kbd>P</kbd> | Show or hide all wall polygons |
| <kbd>J</kbd> | Show or hide the polygon numbers |
| <kbd>T</kbd> | Test figure |
| <kbd>U</kbd> | Preview: only the area and the lit test figure |
| <kbd>R</kbd> | Tile grid (64 × 64 pixels), with the tile number in the status bar |
| <kbd>X</kbd> | Overlay check |
| <kbd>K</kbd> | Show the search map, also while editing wall polygons |
| <kbd>I</kbd> | Overview at the bottom left while painting a map |

### Switching modes

| Key | Action |
|---|---|
| <kbd>S</kbd> | Switch between wall polygons and search map |
| <kbd>H</kbd> | Switch between wall polygons and height map |
| <kbd>L</kbd> | Switch between wall polygons and light map |

### Polygons

These work for wall polygons. Drawing, selecting and moving work the same way for the yellow polygons on search and height maps.

![Draw a polygon](images/Weditor01.webp)

| Key | Action |
|---|---|
| <kbd>N</kbd> | Draw a new wall polygon |
| <kbd>V</kbd> | Select and move |
| <kbd>Enter</kbd> | Close the polygon |
| <kbd>Backspace</kbd> | While drawing: remove the last point |
| <kbd>Esc</kbd> | Cancel drawing, clear the selection |
| Arrow keys | Move the selected points by 1 pixel. If no point is selected, move the whole polygon |
| <kbd>Shift</kbd> + arrow keys | Move by 10 pixels |
| <kbd>Tab</kbd> / <kbd>Shift</kbd>+<kbd>Tab</kbd> | Next / previous point |
| <kbd>Del</kbd> | Delete the selected points or polygons |
| <kbd>Ctrl</kbd>+<kbd>C</kbd> / <kbd>Ctrl</kbd>+<kbd>V</kbd> | Copy / paste, also into another WED |
| <kbd>Ctrl</kbd>+<kbd>A</kbd> | Select all |
| <kbd>M</kbd> / <kbd>Shift</kbd>+<kbd>M</kbd> | Mirror horizontally / vertically |
| <kbd>B</kbd> | Shade wall on or off (wall polygons only) |
| <kbd>W</kbd> | Fill the polygon with white (wall polygons only, display only, nothing is saved) |

![Finished wallgroups](images/Weditor03.webp)

![Ingame](images/Weditor04.webp)

### Painting maps

| Key | Action |
|---|---|
| <kbd>B</kbd> | Brush |
| <kbd>G</kbd> | Polygon |
| <kbd>E</kbd> | Fill a connected area |
| <kbd>V</kbd> | Select polygons that are not saved yet (search and height map) |
| <kbd>C</kbd> | Light map: apply colour |
| <kbd>A</kbd> | Light map: lighten |
| <kbd>D</kbd> | Light map: darken |

## Mouse

| Action | Effect |
|---|---|
| Wheel | Zoom to the mouse pointer |
| <kbd>Space</kbd> + left button, or middle button | Move the map |

**Polygons**

| Action | Effect |
|---|---|
| Click | Select a polygon. Click again to select the one below |
| Drag a point | Move the point |
| Click on an edge | Add a point, which can be dragged right away |
| Drag the area | Move the whole selected polygon |
| <kbd>Shift</kbd> + click | Select several points or polygons |
| Drag a frame on empty ground | Select the points inside |
| Double-click while drawing | Set the last point and close the polygon |
| Click on point 1 while drawing | Close the polygon |
| Right-click | Menu with copy, paste, mirror and set baseline |

**Brush and fill**

| Action | Effect |
|---|---|
| <kbd>Shift</kbd> + click | Straight line from the last point (brush) |
| <kbd>Shift</kbd> + wheel | Brush size |
| <kbd>Ctrl</kbd> + wheel | Light map: soft edge of the brush |
| Right-click | Pick the colour under the mouse |
| <kbd>Alt</kbd> + right-click | Light map: pick the colour from the area |
| Click in the overview | Jump to that place |

## Wall polygons

### The baseline

The edge between the first two points is the baseline and is drawn in red. It decides what is in front of the wall and what is behind it.

- **Solid red line:** the baseline is in effect. Only what stands behind it gets covered.
- **Dashed red line:** the baseline has no effect, and the wall always covers.

To use a different edge, right-click it and choose **Set this edge as baseline**.

### Flags

New polygons start with all flags off. The flags can also be entered as a number.

| Flag | Value | Effect |
|---|---|---|
| Shade wall | 1 | The baseline is in effect. Without it, the wall always covers |
| Semi transparent | 2 | Whatever is covered stays half visible |
| Hovering wall | 4 | Points 1 and 2 are only the baseline and not part of the area, which starts with point 3. The polygon needs at least five points |
| Cover animations | 8 | Also covers area animations |

Single points can be placed exactly by typing their X and Y coordinates on the right. The test figure (<kbd>T</kbd>) follows the mouse and shows what would be covered.

## Search map

![Search map with a yellow polygon](images/searchmap.webp)

Press <kbd>S</kbd>, pick a colour on the right and paint. One cell covers 16 × 12 pixels of the area. If there is no `...SR.bmp` yet, Weditor can create one.

**Large areas** are quickest with polygons:

1. Press <kbd>G</kbd> and click the outline.
2. Double-click to close it, then choose the colour from the menu.
3. The yellow polygon stays editable until you save. You can move it, drag its points, recolour it or copy it.
4. Saving merges it into the search map and the outline disappears. <kbd>Ctrl</kbd>+<kbd>Z</kbd> brings it back.

A polygon fills all cells whose centre lies inside the outline.

### Colours

The names are based on DLTCEP. The footstep sounds follow the search map table of the [IESDP](https://gibberlings3.github.io/iesdp/appendices/search.html) for BG2.

| No. | Name | Walkable | Footsteps |
|---|---|---|---|
| 0 | Solid obstacle | no, blocks sight | |
| 1 | Sand | yes | WAL_04 |
| 2 | Wood 2 | yes | WAL_MT, normal |
| 3 | Wood 3 | yes | WAL_02, creaking |
| 4 | Stone 1 | yes | WAL_05, echoey |
| 5 | Soft surface | yes | WAL_06 |
| 6 | Shallow water | yes | WAL_01 |
| 7 | Stone 2 | yes | WAL_03, no echo |
| 8 | Light obstacle | no, can be seen across | |
| 9 | Wood 1 | yes | WAL_02, creaking |
| 10 | Side wall | no, blocks sight | |
| 11 | Snow | yes | WAL_01 |
| 12 | Deep water | no, can be seen across | |
| 13 | Roof | no, blocks sight | |
| 14 | Worldmap Exit | yes, leads to the world map | |
| 15 | Grass | yes | WAL_04 |

![Searchmap overlay](images/Weditor02.webp)

## Height map

Press <kbd>H</kbd>. The tools are the same as for the search map.

The height map only shifts the figure up or down inside its foot circle. The circle and the paths stay the same. Orange raises the figure, blue lowers it.

**Set everything to 0** fills the whole map with the neutral value, so that the figure stands exactly in its circle everywhere. After that, you only need to adjust stairs and similar places. Some heights are missing, because the game palette has no usable colour for −6, −1 and +5 pixels.

## Light map

![Light map editing](images/lightmap.webp)

Press <kbd>L</kbd>. The light map decides how brightly and in which colour figures are lit. It uses the same cells of 16 × 12 pixels as the search map.

- **Brush:** size, soft edge and strength are adjustable. Several strokes add up.
- **Lighten** and **Darken** keep the hue and are handy for light sources and shadows.
- **Polygon** fills an outline at once, with the same soft edge as the brush.
- **Outdoor (255)** and **Dungeon (128)** fill the whole map with an even light.
- **Brightness** changes the chosen colour without changing its hue. This helps with colours picked from the area, which are often dark.

You paint in full colour, but the file is **always saved with 8 bit**, because 24-bit light maps can crash the game. An open 24-bit light map is converted when you save, even without changes. The night WED (`...N.WED`) uses `...LN.bmp`.

## Test figure and preview

![Preview with the lit test figure](images/preview.webp)

The test figure (<kbd>T</kbd>) follows the mouse. It is covered by walls, shifted by the height map and lit by the light map, even if none of them is visible. Covered parts show as an orange silhouette.

While you paint the light map, <kbd>T</kbd> hides everything except the area and the lit figure. Press it again to go on painting.

The preview (<kbd>U</kbd>) hides everything except the area and the figure. Dragging moves the map, <kbd>U</kbd> or <kbd>Esc</kbd> ends the preview.

The figure is stored in `figur.bam`. You can replace it with any BAM V1 file, the first sequence is used.

## Area list

<kbd>O</kbd> lists all WEDs of your mod with their number of wall groups. Areas without any are red, so you can see where there is still work to do. If an area needs no wall groups, check it off.

## Overlays with DLTCEP

Weditor does not create overlays itself, but it can draw the exact shoreline for them:

1. Draw the shore as an ordinary wall polygon and save.
2. Work with a palette-based TIS. In DLTCEP, select the overlay and the polygon, then use **Make overlay**.
3. Convert the TIS to PVRZ, for example with Near Infinity.

DLTCEP skips a tile if the polygon has no point in it and none of the tile's corners lies inside the polygon. The overlay check (<kbd>X</kbd>) outlines these tiles for the selected polygon. An extra point on the edge inside such a tile fixes it.

## Saving and backups

- <kbd>Ctrl</kbd>+<kbd>S</kbd> saves the WED, the search map, the height map and the light map, but only those that were changed.
- In the WED, only wall polygons, vertices and wall groups change. Doors stay as they are.
- If there is a night WED, the wall polygons can be saved to it as well (check box at the bottom right).
- Every file is backed up before it is overwritten. **File > Open backups** shows the folder. The last 30 versions of each file are kept.

## Limitations

- Door polygons are not shown and cannot be edited.
- Weditor needs an existing WED. It does not create new areas.
- Files that exist only inside the game's BIFFs are not found. Export them first, for example with Near Infinity.
- IETME's `slh` files are not read.
- The test figure is an approximation. The game has the final say.

## Credits and license

© 2026 Acifer. Developed with the help of Claude (Anthropic).

Released under the [MIT License](LICENSE).

The animation in `figur.bam` comes from Baldur's Gate and belongs to its rights holders. It is not covered by the MIT License.

Weditor uses [PySide6/Qt](https://doc.qt.io/qtforpython-6/) (LGPLv3) and [numpy](https://numpy.org) (BSD), which are installed separately.

Thanks to the [IESDP](https://gibberlings3.github.io/iesdp/), [Near Infinity](https://github.com/NearInfinityBrowser/NearInfinity) and [GemRB](https://github.com/gemrb/gemrb) for their knowledge of the file formats.
