Weditor 0.7.2
===========

Draws and moves the wall polygons (wall groups) of an existing WED and paints
the search map (...SR.bmp) and height map (...HT.bmp) of an Infinity Engine area.
Start: "Weditor.bat". You can also drop a WED onto the bat or into the window.
Python 3.11 or newer is required. The first start installs PySide6 and numpy.

The map is read directly from TIS and PVRZ, nothing gets unpacked. The files are
looked up next to the WED and in the mod folder, or use File > Choose TIS.

English or German: View > Sprache / Language.

MOUSE
  Wheel                      zoom to the mouse pointer, up to 6400 %
  Space + left button        move the map (middle button works too)
  Click                      select a polygon; click again: the one below
  Drag a point               move the point
  Click on an edge           new point, can be dragged right away
  Drag the area              move the whole selected polygon
  Shift + click              select several points or polygons
  Drag a frame               select the points inside
  Right-click                copy, paste, mirror, set baseline

KEYS
  N  draw                    V  select
  Double-click, Enter or     close the polygon and go back to Select
  click on point 1
  Backspace                  remove the last point
  Esc                        cancel, clear the selection
  Arrow keys                 1 pixel, with Shift 10 pixels
  Tab, Shift+Tab             next, previous point
  Del                        delete point or polygon
  B                          shade wall on or off
  W                          fill polygon white (display only)
  M, Shift+M                 mirror horizontally, vertically
  H, J, T                    polygons, numbers, test figure
  R                          tile grid (64 x 64), tile number in the status bar
  O                          overlay check
  F, 1                       fit, 100 %
  Ctrl+Z, Ctrl+Y, Ctrl+S     undo, redo, save

SEARCH MAP
  S                          switch between wall groups and search map
  K                          show the search map, also with the wall groups
  P, G, E, V                 brush, polygon, fill, select
  I                          overview at the bottom left; click in it to jump
  Shift + click              straight line from the last point (brush)
  Shift + wheel              brush size
  Right-click                pick the colour under the mouse (brush, fill)
  Polygon: click an outline, double-click closes it, then choose the colour. The
  yellow polygon stays editable: drag points, click an edge, recolour, copy.
  Saving merges it into the map and it disappears. Ctrl+Z brings it back.
  The colour names are those of DLTCEP. For wood and stone, the brackets give the sound
  of the footsteps according to the IESDP (BG2).
  One cell covers 16 x 12 pixels of the area. A polygon fills all cells whose
  centre lies inside the outline; they are previewed while you draw.
  Weditor looks for the SR.bmp next to the WED and in the mod folder. If there is
  none, it can create a new one. IETME's slh files are not read.

HEIGHT MAP
  X                          switch between wall groups and height map
  Same tools as for the search map. The height map only shifts the figure inside
  its foot circle, not the circle and not the paths. Orange raises, blue lowers.
  "Set everything to 0" fills with the neutral value: the figure stands exactly
  in the circle everywhere. The test figure shows the effect at the mouse. Some
  heights are missing: the game palette has no usable colour for -6, -1 and +5.

OVERLAYS WITH DLTCEP
  Draw the shore as an ordinary polygon in Weditor and save. In DLTCEP select the
  overlay and the polygon, then "Make overlay". With O, Weditor outlines tiles of
  the selected polygon that DLTCEP would skip. An extra point on the edge inside
  that tile fixes it.

BASELINE
  The edge between the first two points is red. Solid: it is in effect.
  Dashed: shade wall is off, the wall always covers.
  For hovering walls, points 1 and 2 are only the baseline and the area starts
  with point 3, so the polygon needs at least five points.

SAVING
  Ctrl+S saves WED, search map and height map, but only what was changed.
  In the WED only wall polygons, vertices and wall groups change. Doors stay as
  they are. A backup is made before every save (File > Open backups).
  If there is a night WED, it can be saved along (check box at the bottom right).

LIMITS
  Door polygons are not shown. Maps that exist only in the game's BIFFs are not
  found. The test figure is an approximation.

AUTHOR AND LICENSE
  Weditor, (c) 2026 Acifer. Developed with the help of Claude (Anthropic).
  MIT License, see LICENSE.txt: you may use, change and share it as long as the
  copyright notice stays in place. No warranty of any kind.
  Uses PySide6/Qt (LGPLv3) and numpy (BSD), which are installed separately.
  Thanks to the IESDP, Near Infinity and GemRB for their knowledge of the file
  formats.
