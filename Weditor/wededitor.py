"""Weditor: Wandpolygone (Wallgroups), Searchmap, Heightmap und Lightmap von Infinity-Engine-Areas zeichnen.

Copyright (c) 2026 Acifer. MIT License, siehe LICENSE.txt. Developed with the help of Claude (Anthropic)."""
import datetime
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QEvent, QLibraryInfo, QLocale, QPoint, QSettings, QSize, Qt, QTimer, QTranslator, QUrl
from PySide6.QtGui import QAction, QActionGroup, QColor, QDesktopServices, QIcon, QIntValidator, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QDockWidget, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton, QSizePolicy, QSlider,
                               QStackedWidget, QToolBar, QToolButton, QVBoxLayout, QWidget)

import files
import height
import lang
import light
import paint
import search
import tiles
from areas import Areas, mod_root
from canvas import Canvas
from files import EditorError
from lang import tr
from model import Model
from paint import BRUSH, FILL, POLY, SELECT
from ui import ask, icon, tell, theme
from wed import ANIMS, HOVER, SEMI, SHADE, Wed

VERSION = '0.8.2'
CFG = 'wededitor.json'
U = Qt.ItemDataRole.UserRole
WARN = QMessageBox.Icon.Warning
ABOUT = ('Weditor {}\n© 2026 Acifer\nEntwickelt mit Hilfe von Claude (Anthropic).\n\n'
         'Freie Software unter der MIT-Lizenz, siehe LICENSE.txt. Ohne jede Gewähr.\n\n'
         'Benutzt PySide6/Qt (LGPLv3) und numpy (BSD).\n'
         'Dank an die IESDP, Near Infinity und GemRB für ihr Wissen über die Dateiformate.')
FLAGS = ((SHADE, 'Shade wall', 'Baseline an: Verdeckt nur, was hinter der roten Linie steht. Ohne Haken verdeckt die Wand immer. (B)'),
         (SEMI, 'Semi transparent', 'Verdecktes bleibt halb sichtbar'),
         (HOVER, 'Hovering wall', 'Schwebend: Punkt 1 und 2 sind nur die Baseline und gehören nicht zur Fläche'),
         (ANIMS, 'Cover animations', 'Verdeckt auch Area-Animationen'))


class Num(QLineEdit):
    """Zahlenfeld. Die Leertaste gehört auch hier der Karte."""

    def __init__(self, canvas, top):
        super().__init__()
        self.canvas = canvas
        self.setValidator(QIntValidator(0, top, self))
        self.returnPressed.connect(canvas.setFocus)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Space:
            if not e.isAutoRepeat():
                self.canvas.hold_space(True)
        elif e.key() == Qt.Key.Key_Escape:
            self.undo_all()
            self.canvas.setFocus()
        else:
            super().keyPressEvent(e)

    def undo_all(self):
        self.setText(self.property('ist') or '')

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.canvas.hold_space(False)
        else:
            super().keyReleaseEvent(e)

    def put(self, v, hint=''):
        t = '' if v is None else str(v)
        self.setProperty('ist', t)
        self.setPlaceholderText(hint)
        if self.text() != t:
            self.setText(t)


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = files.load_json(CFG, {})
        self.wed = self.stamp = None
        self.fig_before, self.fig_was, self.pages, self.tone = False, False, {}, [1, 1, 1]
        self.loading = self.leaving = False
        self.resize(1500, 940)
        self.setAcceptDrops(True)
        self.cv = Canvas()
        self.setCentralWidget(self.cv)
        self.build()
        self.cv.changed.connect(self.on_change)
        self.cv.picked.connect(self.on_pick)
        self.cv.moved.connect(self.on_move)
        self.cv.mode.connect(self.on_mode)
        self.cv.closed.connect(self.color_menu)
        self.cv.menu.connect(self.context)
        self.cv.leave.connect(self.a_clean.trigger)
        self.cv.say.connect(self.say)
        s = self.settings()
        if s.value('geometry'):
            self.restoreGeometry(s.value('geometry'))
        if s.value('state'):
            self.restoreState(s.value('state'), 1)
        self.on_change()

    @staticmethod
    def settings():
        return QSettings(str(files.config_dir() / 'wedfenster.ini'), QSettings.Format.IniFormat)

    # ------------------------------------------------ Aufbau
    def act(self, menu, text, fn, key='', check=None, tip=''):
        a = QAction(text, self)
        if check is not None:
            a.setCheckable(True)
            a.setChecked(check)
        a.triggered.connect(lambda *_: fn())
        if key:
            a.setShortcuts([QKeySequence(k) for k in ([key] if isinstance(key, str) else key)])
            k = a.shortcuts()[0].toString(QKeySequence.SequenceFormat.NativeText)
            a.setToolTip(f'{tip or text.rstrip(" …")} ({k})')
        menu.addAction(a)
        return a

    def build(self):
        cv, mb = self.cv, self.menuBar()
        m = mb.addMenu(tr('Datei'))
        self.a_open = self.act(m, tr('Öffnen …'), self.pick_area, ['O', 'Ctrl+O'], None, tr('Alle Areas der Mod mit der Anzahl ihrer Wallgroups'))
        self.a_file = self.act(m, tr('Einzelne Datei öffnen …'), self.pick, 'Ctrl+Shift+O')
        self.m_recent = m.addMenu(tr('Zuletzt geöffnet'))
        self.a_save = self.act(m, tr('Speichern'), self.save, 'Ctrl+S')
        self.a_reload = self.act(m, tr('Neu einlesen'), self.reload, 'F5')
        m.addSeparator()
        self.a_tis = self.act(m, tr('TIS auswählen …'), self.pick_tis)
        self.act(m, tr('Sicherungen öffnen'), self.show_backups)
        m.addSeparator()
        self.act(m, tr('Beenden'), self.close)
        m = mb.addMenu(tr('Bearbeiten'))
        self.a_undo = self.act(m, tr('Rückgängig'), lambda: self.undo(True), 'Ctrl+Z')
        self.a_redo = self.act(m, tr('Wiederholen'), lambda: self.undo(False), ['Ctrl+Y', 'Ctrl+Shift+Z'])
        m.addSeparator()
        self.a_copy = self.act(m, tr('Kopieren'), self.copy, 'Ctrl+C')
        self.a_paste = self.act(m, tr('Einfügen'), self.paste, 'Ctrl+V')
        self.a_mx = self.act(m, tr('Horizontal spiegeln'), lambda: cv.do(lambda m: m.mirror(0)), 'M')
        self.a_my = self.act(m, tr('Vertikal spiegeln'), lambda: cv.do(lambda m: m.mirror(1)), 'Shift+M')
        m.addSeparator()
        self.a_white = self.act(m, tr('Weiß füllen'), self.toggle_white, 'W', None, tr('Gewähltes Polygon weiß gefüllt zeigen, nur Anzeige'))
        self.a_shade = self.act(m, tr('Shade wall umschalten'), self.toggle_shade, 'B')
        self.a_all = self.act(m, tr('Alles auswählen'), self.select_all, 'Ctrl+A')
        self.a_del = QAction(tr('Löschen\tEntf'), self)
        self.a_del.triggered.connect(lambda *_: cv.remove())
        m.addAction(self.a_del)
        m = mb.addMenu(tr('Ansicht'))
        self.a_polys = self.act(m, tr('Polygone'), self.toggles, 'P', True, tr('Alle Polygone zeigen oder verbergen'))
        self.a_nums = self.act(m, tr('Nummern'), self.toggles, 'J', True, tr('Nummern zeigen oder verbergen'))
        self.a_fig = self.act(m, tr('Testfigur'), self.toggle_figure, 'T', False, tr('Figur an der Maus zeigt, was verdeckt wird'))
        self.a_shine = self.act(m, tr('Figur beleuchten'), self.toggles, '', True, tr('Die Testfigur bekommt Licht und Farbe aus der Lightmap'))
        self.a_clean = self.act(m, tr('Vorschau'), self.toggle_clean, 'U', False,
                                tr('Nur Area und Testfigur, beleuchtet wie im Spiel. U oder Esc beendet die Vorschau'))
        self.a_tiles = self.act(m, tr('Tileraster'), self.toggles, 'R', False, tr('Raster der 64 × 64 Pixel großen Tiles'))
        self.a_missed = self.act(m, tr('Overlay-Prüfung'), self.toggles, 'X', False,
                                 tr('Umrandet beim gewählten Polygon die Tiles, die DLTCEP bei „Make overlay“ auslassen würde'))
        self.a_mini = self.act(m, tr('Miniatur der Karte'), self.toggles, 'I', True, tr('Kleine Übersicht unten links. Klick darin springt dorthin'))
        self.a_sr_show = self.act(m, tr('Searchmap einblenden'), self.toggle_sr, 'K', False, tr('Searchmap durchscheinend über die Karte legen'))
        m.addSeparator()
        self.a_fit = self.act(m, tr('Einpassen'), cv.fit, 'F')
        self.a_one = self.act(m, '100 %', lambda: cv.zoom_at(1, cv.mouse), '1')
        self.act(m, tr('Größer'), lambda: cv.zoom_at(cv.zoom * 1.5, cv.mouse), ['+', 'Ctrl++'])
        self.act(m, tr('Kleiner'), lambda: cv.zoom_at(cv.zoom / 1.5, cv.mouse), ['-', 'Ctrl+-'])

        m.addSeparator()
        sub, group = m.addMenu('Sprache / Language'), QActionGroup(self)
        for code, name in lang.LANGS.items():
            group.addAction(self.act(sub, name, lambda code=code: self.set_language(code), '', code == lang.now))
        self.a_lang = group.actions()
        m = mb.addMenu(tr('Karten'))
        self.a_paint = self.act(m, tr('Searchmap'), lambda: self.paint_mode(self.cv.search if self.a_paint.isChecked() else None), 'S', False,
                                tr('Zwischen Wallgroups und Searchmap wechseln'))
        self.a_paint.setText(tr('Searchmap bemalen'))
        self.a_paint.setIconText(tr('Searchmap'))
        self.a_height = self.act(m, tr('Heightmap'), lambda: self.paint_mode(self.cv.height_ if self.a_height.isChecked() else None), 'H', False,
                                 tr('Zwischen Wallgroups und Heightmap wechseln'))
        self.a_height.setText(tr('Heightmap bemalen'))
        self.a_height.setIconText(tr('Heightmap'))
        self.a_light = self.act(m, tr('Lightmap'), lambda: self.paint_mode(self.cv.light if self.a_light.isChecked() else None), 'L', False,
                                tr('Zwischen Wallgroups und Lightmap wechseln'))
        self.a_light.setText(tr('Lightmap bemalen'))
        self.a_light.setIconText(tr('Lightmap'))
        m.addSeparator()
        self.a_tools = {}
        for t, name, key, tip in ((SELECT, tr('Auswählen'), 'V', tr('Gezeichnete Polygone wählen, verschieben, umfärben')),
                                  (BRUSH, tr('Pinsel'), 'B', tr('Malen. Umschalt + Klick zieht eine gerade Linie')),
                                  (POLY, 'Polygon', 'G', tr('Umriss klicken, Doppelklick schließt, dann die Farbe wählen')),
                                  (FILL, tr('Füllen'), 'E', tr('Zusammenhängende Fläche füllen'))):
            self.a_tools[t] = self.act(m, name, lambda t=t: self.pick_tool(t), key, t == BRUSH, tip)
        m.addSeparator()
        self.a_modes = {}
        for t, name, key, tip in ((light.COLOR, tr('Farbe auftragen'), 'C', tr('Die gewählte Farbe auftragen')),
                                  (light.LIGHTEN, tr('Aufhellen'), 'A', tr('Heller machen, der Farbton bleibt')),
                                  (light.DARKEN, tr('Abdunkeln'), 'D', tr('Dunkler machen, der Farbton bleibt'))):
            self.a_modes[t] = self.act(m, name, lambda t=t: self.pick_mode(t), key, t == light.COLOR, tip)
        self.a_modes[light.COLOR].setIconText(tr('Farbe'))
        m.addSeparator()
        self.a_sr_open = self.act(m, tr('Andere Searchmap öffnen …'), lambda: self.pick_map(self.cv.search))
        self.a_sr_new = self.act(m, tr('Neue Searchmap anlegen …'), lambda: self.new_map(self.cv.search))
        self.a_ht_open = self.act(m, tr('Andere Heightmap öffnen …'), lambda: self.pick_map(self.cv.height_))
        self.a_ht_new = self.act(m, tr('Neue Heightmap anlegen …'), lambda: self.new_map(self.cv.height_))
        self.a_lm_open = self.act(m, tr('Andere Lightmap öffnen …'), lambda: self.pick_map(self.cv.light))
        self.a_lm_new = self.act(m, tr('Neue Lightmap anlegen …'), lambda: self.new_map(self.cv.light))

        m = mb.addMenu(tr('Hilfe'))
        self.act(m, tr('Anleitung'), self.show_manual, 'F1')
        self.act(m, tr('Über Weditor'), self.about)

        tb = QToolBar(tr('Werkzeuge'), movable=False)
        tb.setObjectName('werkzeuge')
        tb.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(tb)
        self.a_sel = self.act(QMenu(self), tr('Auswählen'), lambda: cv.draw_mode(False), 'V', True, tr('Auswählen und verschieben'))
        self.a_draw = self.act(QMenu(self), tr('Zeichnen'), lambda: cv.draw_mode(True), 'N', False, tr('Neues Polygon zeichnen'))
        for group in ((self.a_open, self.a_save, self.a_undo, self.a_redo), (self.a_paint, self.a_height, self.a_light), (self.a_sel, self.a_draw),
                      (self.a_polys, self.a_nums, self.a_tiles, self.a_fig, self.a_clean), (self.a_fit,)):
            for a in group:
                tb.addAction(a)
                tb.widgetForAction(a).setFocusPolicy(Qt.FocusPolicy.NoFocus)
            w = QWidget()
            w.setFixedWidth(10)
            tb.addWidget(w)
        tb.widgetForAction(self.a_save).setObjectName('primary')
        tb.setIconSize(QSize(20, 20))
        for a, name in ((self.a_undo, 'undo'), (self.a_redo, 'redo'), (self.a_fit, 'fit')):
            a.setIcon(icon(name))           # als Zeichen, sonst wird die Leiste zu breit
            a.setIconVisibleInMenu(False)

        w = QWidget()
        w.setMinimumWidth(290)
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(8)
        self.l_poly = QLabel(objectName='section')
        v.addWidget(self.l_poly)
        self.c_flags = []
        for bit, t, tip in FLAGS:
            c = QCheckBox(t, toolTip=tr(tip))
            c.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            c.clicked.connect(lambda _=0, bit=bit, c=c: self.flag(bit, c))
            v.addWidget(c)
            self.c_flags.append((bit, c))
        self.b_white = QPushButton(tr('Weiß füllen'), checkable=True,
                                   toolTip=tr('Gewähltes Polygon weiß gefüllt zeigen, nur Anzeige') + ' (W)')
        self.b_white.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.b_white.setStyleSheet('QPushButton:checked { background: #e6ebe7; color: #101513; }')
        self.b_white.clicked.connect(self.toggle_white)
        v.addWidget(self.b_white)
        g = QGridLayout()
        g.setVerticalSpacing(8)
        v.addLayout(g)
        self.e_flags = Num(cv, 255)
        self.e_flags.setToolTip(tr('Alle Flags als Zahl, 0 bis 255'))
        self.e_flags.editingFinished.connect(self.flags_typed)
        g.addWidget(QLabel(tr('Flags als Zahl')), 0, 0, 1, 2)
        g.addWidget(self.e_flags, 0, 2, 1, 2)
        self.l_pt = QLabel(objectName='section')
        g.addWidget(self.l_pt, 1, 0, 1, 4)
        self.e_xy = []
        for k, t in enumerate('XY'):
            e = Num(cv, 65535)
            e.editingFinished.connect(lambda k=k: self.xy_typed(k))
            g.addWidget(QLabel(t), 2, 2 * k)
            g.addWidget(e, 2, 2 * k + 1)
            self.e_xy.append(e)
        self.l_list = QLabel(objectName='section')
        v.addWidget(self.l_list)
        self.lst = QListWidget(toolTip=tr('Haken: sichtbar. Doppelklick: hinzoomen.'))
        self.lst.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.lst.itemSelectionChanged.connect(self.list_picked)
        self.lst.itemChanged.connect(self.list_checked)
        self.lst.itemDoubleClicked.connect(lambda it: self.show_poly(it.data(U), True))
        v.addWidget(self.lst, 1)
        h = QHBoxLayout()
        for t, fn in ((tr('Alle zeigen'), lambda: self.hide_all('')), (tr('Alle verbergen'), lambda: self.hide_all('all')),
                      (tr('Nur Auswahl'), lambda: self.hide_all('sel'))):
            b = QPushButton(t)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setStyleSheet('padding: 6px 6px;')
            b.clicked.connect(lambda _=0, fn=fn: fn())
            h.addWidget(b)
        v.addLayout(h)
        self.c_twin = QCheckBox()
        self.c_twin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        v.addWidget(self.c_twin)
        d = QDockWidget(tr('Wallgroups'), self)
        d.setObjectName('wallgroups')
        d.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable)
        d.setWidget(QWidget())
        self.panel = QStackedWidget()
        self.panel.addWidget(w)
        self.walls = w
        for p in self.cv.maps:
            self.pages[p] = self.build_light(p) if p.light else self.build_map(p)
            self.panel.addWidget(self.pages[p])
        self.dock = d
        d.setWidget(self.panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, d)
        self.l_info = QLabel()
        self.l_pos = QLabel()
        self.l_info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.statusBar().addWidget(self.l_info, 1)
        self.statusBar().addPermanentWidget(self.l_pos)

    def build_map(self, p):
        """Seitenleiste für Searchmap oder Heightmap."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(8)
        h = QGridLayout()
        for n, a in enumerate(self.a_tools.values()):
            b = QToolButton()
            b.setDefaultAction(a)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            h.addWidget(b, n // 2, n % 2)
        v.addLayout(h)

        def slider(lo, hi, now, fn):
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(lo, hi)
            s.setValue(now)
            s.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            s.valueChanged.connect(lambda n: fn(p, n))
            return s
        w.l_size, w.l_alpha = QLabel(), QLabel()
        w.s_size = slider(1, paint.MAX, p.size, self.size_moved)
        w.s_size.setToolTip(tr('Auch mit Umschalt + Mausrad'))
        w.s_alpha = slider(5, 100, round(p.alpha * 100), self.alpha_moved)
        for l, s in ((w.l_size, w.s_size), (w.l_alpha, w.s_alpha)):
            v.addWidget(l)
            v.addWidget(s)
        v.addWidget(QLabel(tr('Höhe der Figur') if p.high else tr('Farbe'), objectName='section'))
        w.colors = QListWidget()
        w.colors.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        w.colors.setIconSize(QSize(26, 16))
        for i in p.choices:
            it = QListWidgetItem(self.swatch(p, i), self.color_name(p, i))
            if p.high:
                it.setToolTip(tr('Farbe {} der Heightmap', i))
            else:
                name, walk, sight = search.KINDS[i]
                it.setToolTip((tr('Begehbar') if walk else tr('Nicht begehbar')) + (tr(', Sicht frei') if sight else tr(', sperrt die Sicht')) +
                              (tr(', Schrittgeräusch {}', search.SOUND[i]) if search.SOUND[i] else ''))
                if not walk:
                    it.setForeground(QColor('#ffab91'))
            w.colors.addItem(it)
        w.colors.currentRowChanged.connect(lambda n: self.color_picked(p, n))
        w.colors.itemClicked.connect(lambda it: self.color_picked(p, w.colors.row(it)))
        v.addWidget(w.colors, 1)
        if p.high:
            b = QPushButton(tr('Alles auf 0'), toolTip=tr('Die ganze Karte neutral füllen: Die Figur steht überall genau im Kreis.'))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(self.height_zero)
            v.addWidget(b)
        v.addWidget(QLabel(tr('Orange hebt die Figur, Blau senkt sie. Der Fußkreis bleibt stehen.') if p.high else
                           tr('Rötliche Einträge sind nicht begehbar.'), objectName='soft', wordWrap=True))
        w.l_file = QLabel(objectName='soft', wordWrap=True)
        v.addWidget(w.l_file)
        return w

    def build_light(self, p):
        """Seitenleiste für die Lightmap."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(8)

        def button(text, fn, tip=''):
            b = QPushButton(text, toolTip=tip)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda *_: fn())
            return b

        def row(acts):
            h = QHBoxLayout()
            for a in acts:
                b = QToolButton()
                b.setDefaultAction(a)
                b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
                b.setStyleSheet('padding: 6px 4px;')
                h.addWidget(b)
            v.addLayout(h)

        def slider(name, lo, hi, fn, tip=''):
            s, l = QSlider(Qt.Orientation.Horizontal, toolTip=tip), QLabel()
            s.setRange(lo, hi)
            s.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            s.valueChanged.connect(lambda n: fn(p, n))
            setattr(w, 's_' + name, s)
            setattr(w, 'l_' + name, l)
            v.addWidget(l)
            v.addWidget(s)
        row([self.a_tools[t] for t in (BRUSH, POLY, FILL)])
        row(self.a_modes.values())
        slider('size', 1, p.max, self.size_moved, tr('Auch mit Umschalt + Mausrad'))
        slider('soft', 0, 100, self.soft_moved, tr('Wie weich der Rand ausläuft. Auch mit Strg + Mausrad'))
        slider('power', 1, 100, self.power_moved, tr('Wie stark ein Pinselstrich wirkt. Mehrere Striche verstärken sich'))
        v.addWidget(QLabel(tr('Farbe'), objectName='section'))
        w.b_color = button('', self.choose_color, tr('Farbe wählen'))
        v.addWidget(w.b_color)
        slider('bright', 0, 255, self.bright_moved, tr('Helligkeit der gewählten Farbe, der Farbton bleibt'))
        v.addWidget(QLabel(tr('Rechtsklick nimmt die Farbe aus der Lightmap auf, Alt + Rechtsklick aus der Area.'), objectName='soft', wordWrap=True))
        v.addWidget(QLabel(tr('Ganze Karte füllen'), objectName='section'))
        h = QHBoxLayout()
        for t, n in ((tr('Outdoor (255)'), light.OUTDOOR), (tr('Dungeon (128)'), light.DUNGEON)):
            h.addWidget(button(t, lambda n=n: self.fill_light(n)))
        v.addLayout(h)
        v.addStretch(1)
        slider('alpha', 0, 100, self.alpha_moved, tr('Nur für die Anzeige. Bei 0 % ist die Lightmap unsichtbar'))
        w.s_alpha.blockSignals(True)            # die Seite ist noch nicht eingetragen
        w.s_alpha.setValue(round(p.alpha * 100))
        w.s_alpha.blockSignals(False)
        w.l_file = QLabel(objectName='soft', wordWrap=True)
        v.addWidget(w.l_file)
        return w

    # ------------------------------------------------ Lightmap
    def soft_moved(self, p, n):
        p.soft = n / 100
        self.pages[p].l_soft.setText(tr('Weicher Rand: {} %', n))
        self.cv.update()

    def power_moved(self, p, n):
        if not self.loading:
            p.powers[p.mode] = n / 100
        self.pages[p].l_power.setText(tr('Stärke: {} %', n))

    def bright_moved(self, p, n):
        if not self.loading:
            p.color = tuple(round(c * n) for c in self.tone)
            self.show_color(p)

    def show_color(self, p):
        w, (r, g, b) = self.pages[p], p.color
        w.l_bright.setText(tr('Helligkeit: {}', max(p.color)))
        w.b_color.setText(f'{r}, {g}, {b}')
        dark = r * 299 + g * 587 + b * 114 > 128000
        w.b_color.setStyleSheet(f'background: rgb({r}, {g}, {b}); color: {"#101513" if dark else "#ffffff"}; padding: 9px;')
        self.cv.update()

    def choose_color(self):
        p = self.cv.light
        c = QColorDialog.getColor(QColor(*p.color), self, tr('Farbe wählen'))
        if c.isValid():
            p.color, p.mode = (c.red(), c.green(), c.blue()), light.COLOR
            self.on_pick()

    def pick_mode(self, t):
        self.cv.light.mode = t
        self.on_pick()
        self.cv.update()

    def fill_light(self, n):
        cv = self.cv
        if not cv.paint.busy and not cv.draft and not cv.drag:
            cv.light.fill_all(n)

    def toggle_figure(self):
        """Testfigur. In der Lightmap blendet sie alles andere aus, sonst wäre das Licht nicht zu beurteilen."""
        if self.cv.paint.on and self.cv.paint.light:
            self.a_clean.setChecked(self.a_fig.isChecked())
            self.toggle_clean()
            self.a_fig.setChecked(self.cv.clean)
        self.toggles()

    def toggle_clean(self):
        """Vorschau: Area und Testfigur ohne Hilfslinien."""
        cv, on = self.cv, self.a_clean.isChecked()
        if on == cv.clean:
            return
        if on and (cv.drag or cv.paint.busy or cv.draft or not self.wed):
            self.a_clean.setChecked(False)
            return self.say(tr('Erst das offene Polygon schließen (Enter) oder verwerfen (Esc).')) if cv.draft else None
        cv.clean = on
        if on:
            self.fig_was = self.a_fig.isChecked() and not (cv.paint.on and cv.paint.light)
            self.a_fig.setChecked(True)
            if not cv.light.map:
                self.say(tr('Zu dieser Area gibt es keine Lightmap. Die Figur wird deshalb nicht beleuchtet.'))
        else:
            self.a_fig.setChecked(self.fig_was)
        self.toggles()
        self.on_pick()

    # ------------------------------------------------ Karten
    def size_moved(self, p, n):
        p.size = n
        self.pages[p].l_size.setText(tr('Pinsel: 1 Zelle') if n == 1 else tr('Pinsel: {} Zellen', n))
        self.cv.update()

    def alpha_moved(self, p, n):
        p.alpha = n / 100
        self.pages[p].l_alpha.setText(tr('Lightmap sichtbar: {} %', n) if p.light else tr('Deckkraft: {} %', n))
        self.cv.update()

    def color_picked(self, p, n):
        if n >= 0 and not self.loading:
            self.assign(p, p.choices[n])

    def assign(self, p, i):
        """Farbe wählen; gewählte Polygone bekommen sie gleich."""
        p.color = i
        if p.on and p.shapes.sel and not self.cv.drag:
            self.cv.do(lambda m: m.set_flags(i))
        else:
            self.on_pick()
            self.cv.update()

    @staticmethod
    def swatch(p, i):
        pm = QPixmap(26, 16)
        pm.fill(QColor(60, 66, 63))
        g = QPainter(pm)
        g.fillRect(pm.rect(), QColor(*map(int, p.lut[i])))
        g.end()
        return QIcon(pm)

    @staticmethod
    def color_name(p, i):
        if p.high:
            return tr('{} Pixel', f'{height.OFFSET[i]:+d}') if height.OFFSET[i] else tr('0   genau im Kreis')
        name, walk, _ = search.KINDS[i]
        note = tr(search.NOTES[i]) if i in search.NOTES else '' if walk else tr('nicht begehbar')
        return f'{i} - {name}' + (f' ({note})' if note else '')

    def fill_colors(self, m, p):
        for i in p.choices:
            m.addAction(self.swatch(p, i), self.color_name(p, i), lambda i=i: self.assign(p, i))

    def color_menu(self):
        """Nach dem Schließen eines Polygons gleich an der Maus nach der Farbe fragen."""
        p = self.cv.paint
        self.m_color = m = QMenu(self)
        m.addAction(tr('Farbe des Polygons')).setEnabled(False)
        m.addSeparator()
        self.fill_colors(m, p)
        for a in m.actions():
            f = a.font()
            f.setBold(a.text() == self.color_name(p, p.color))
            a.setFont(f)
        at = self.cv.mapToGlobal((self.cv.mouse or self.cv.rect().center().toPointF()).toPoint()) + QPoint(14, 14)
        QTimer.singleShot(120, lambda: p.shapes.sel and m.popup(at))       # der Doppelklick muss erst zu Ende sein

    def on_mode(self, on):
        """Zeichnen an oder aus, bei den Wallgroups oder auf einer Karte."""
        p = self.cv.paint
        if p.on and p.vector:
            p.tool = POLY if on else BRUSH if p.light else SELECT
        self.a_draw.setChecked(on)
        self.a_sel.setChecked(not on)
        self.on_pick()

    def toggle_white(self):
        """Gewählte Wandpolygone weiß gefüllt zeigen. Gespeichert wird davon nichts."""
        cv, sel = self.cv, set(self.cv.walls.sel)
        if sel and not cv.paint.on:
            cv.white = cv.white - sel if sel <= cv.white else cv.white | sel
            self.on_pick()
            cv.update()

    def pick_tool(self, t):
        if t == SELECT and self.cv.paint.light:
            return self.on_pick()
        self.cv.paint.set_tool(t)
        self.on_pick()

    def height_zero(self):
        if not self.cv.paint.busy and not self.cv.draft and not self.cv.drag:
            self.cv.height_.fill_all(height.ZERO)

    def toggle_sr(self):
        p = self.cv.search
        if self.a_sr_show.isChecked() and not p.map and not self.need_map(p):
            self.a_sr_show.setChecked(False)
        p.show = self.a_sr_show.isChecked()
        self.cv.update()

    def paint_mode(self, new):
        """Wallgroups (None), Searchmap oder Heightmap bearbeiten."""
        if self.cv.clean:
            self.a_clean.setChecked(False)
            self.toggle_clean()
        cv, old = self.cv, self.cv.paint if self.cv.paint.on else None
        if new is old:
            pass
        elif cv.drag or cv.paint.busy or cv.draft:
            if cv.draft:
                self.say(tr('Erst das offene Polygon schließen (Enter) oder verwerfen (Esc).'))
            new = old
        elif new and not new.map and not self.need_map(new):
            new = old
        if new is not old:
            if new and not old:
                cv.draw_mode(False)
                cv.m.select()
            if old:
                old.shapes.select()
                old.on = False
                cv.drawing = False
            cv.paint = new or cv.search
            if new:
                new.on = True
            if old in (cv.height_, cv.light):
                self.a_fig.setChecked(self.fig_before)
            if new in (cv.height_, cv.light):           # Höhe: Die Figur zeigt die Wirkung. Licht: Sie blendet die Karte aus
                self.fig_before = self.a_fig.isChecked()
                self.a_fig.setChecked(new is cv.height_)
            self.toggles()
            if new:
                new.set_tool(new.tool)
            else:
                cv.draw_mode(False)
        self.a_paint.setChecked(new is cv.search)
        self.a_height.setChecked(new is cv.height_)
        self.a_light.setChecked(new is cv.light)
        self.panel.setCurrentWidget(self.pages.get(new, self.walls))
        self.dock.setWindowTitle(self.title(new) if new else tr('Wallgroups'))
        for a in (self.a_sel, self.a_draw):
            a.setVisible(not new)
        self.on_pick()
        cv.refresh()

    @staticmethod
    def title(p):
        return tr('Heightmap') if p.high else tr('Lightmap') if p.light else tr('Searchmap')

    def need_map(self, p):
        """Noch keine Datei: suchen lassen oder anlegen."""
        n = ask(self, self.title(p), tr('{} wurde weder neben der WED noch im Mod-Ordner gefunden.',
                                        search.names(self.wed.path, p.kind.suffix)[-1]),
                tr('BMP auswählen'), tr('Neu anlegen'), tr('Abbrechen'))
        return self.pick_map(p) if n == 0 else self.new_map(p) if n == 1 else False

    def set_map(self, p, m, more=()):
        p.load(m)
        p.stamp = self.mtime(m.path) if m else None
        p.more = [f for f in more if m and f != m.path]
        self.on_change()

    def load_map(self, p, path, more=()):
        try:
            m = p.kind(self.wed.size, path)
        except EditorError as x:
            tell(self, self.title(p), str(x), WARN)
            return False
        self.set_map(p, m, more)
        if m.misfit and not p.high:                     # eine zu kleine Heightmap stört das Spiel nicht
            h, w = m.a.shape[:2]
            tell(self, self.title(p), tr('{} hat {} × {} Zellen, zur Area gehören {} × {}. Ist das die richtige Datei?', Path(path).name, w, h,
                                         m.want[0], m.want[1]), WARN)
        return True

    def drop_ok(self, p):
        """Vor dem Wechsel der Datei: Änderungen sichern?"""
        if not p.dirty:
            return True
        r = ask(self, self.title(p), tr('Änderungen an {} speichern?', p.map.path.name), tr('Speichern'), tr('Verwerfen'), tr('Abbrechen'))
        return self.save() if r == 0 else r == 1

    def pick_map(self, p):
        f, _ = QFileDialog.getOpenFileName(self, tr('{} öffnen', self.title(p)), str(self.wed.path.parent), 'BMP (*.bmp *.BMP)')
        if not f or not self.drop_ok(p) or not self.load_map(p, f):
            return False
        self.cfg.setdefault(p.kind.suffix.lower(), {})[str(self.wed.path)] = f
        self.store()
        return True

    def new_map(self, p):
        path = self.wed.path.with_name(search.names(self.wed.path, p.kind.suffix)[-1])
        if path.exists() and ask(self, self.title(p), tr('{} gibt es schon. Beim Speichern würde sie ersetzt.', path.name),
                                 tr('Trotzdem neu anlegen'), tr('Abbrechen')) == 1:
            return False
        n = 0 if p.high else ask(self, tr('Neue Lightmap'), tr('Womit soll die Karte gefüllt sein?'), tr('Outdoor (255)'), tr('Dungeon (128)'),
                                 tr('Abbrechen')) if p.light else ask(self, tr('Neue Searchmap'), tr('Womit soll die Karte gefüllt sein?'), tr('Schwarz (Hindernis)'),
                                 tr('Weiß (begehbar)'), tr('Abbrechen'))
        if n == 2 or not self.drop_ok(p):
            return False
        fill = height.ZERO if p.high else (light.OUTDOOR, light.DUNGEON)[n] if p.light else 0 if n == 0 else 15
        m = p.kind(self.wed.size, None, fill)
        m.path = path
        self.set_map(p, m)
        return True

    def say(self, t, ms=6000):
        self.statusBar().showMessage(t, ms)

    # ------------------------------------------------ Öffnen
    def pick(self):
        f, _ = QFileDialog.getOpenFileName(self, tr('WED öffnen'), self.cfg.get('dir', ''), 'WED (*.wed *.WED)')
        if f:
            self.open(f)

    def pick_area(self):
        """Area aus der Liste der Mod wählen."""
        root = self.cfg.get('areas_root')
        if self.wed and not (root and Path(root) in self.wed.path.resolve().parents):
            root = mod_root(self.wed.path)
        last = next((x for x in self.cfg.get('recent', []) if Path(x).is_file()), None)
        if last and not (root and Path(root).is_dir()):
            root = mod_root(last)               # beim ersten Mal: die Mod der zuletzt geöffneten Area
        if not root or not Path(root).is_dir():
            root = QFileDialog.getExistingDirectory(self, tr('Ordner der Mod'), self.cfg.get('dir', ''))
        if not root:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            d = Areas(self, root, self.wed and self.wed.path.resolve(), self.cfg.get('no_walls', []))
        finally:
            QApplication.restoreOverrideCursor()
        d.exec()
        self.cfg['areas_root'], self.cfg['no_walls'] = str(d.root), sorted(d.skip)
        self.store()
        if d.path:
            self.open(d.path)
        elif d.other:
            self.pick()

    def open(self, path, quiet=False):
        if not quiet and not self.maybe_save():
            return
        path = Path(path)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            w = Wed(path)
            img, miss, tis = self.read_map(w, self.cfg.get('tis', {}).get(str(path)))
        except EditorError as x:
            bad = str(x)
        else:
            bad = ''
        finally:
            QApplication.restoreOverrideCursor()
        if bad:
            return tell(self, path.name, bad, WARN)
        self.wed, self.stamp = w, self.mtime(path)
        self.cfg['dir'] = str(path.parent)
        self.cfg['recent'] = [str(path)] + [x for x in self.cfg.get('recent', []) if x != str(path)][:11]
        self.store()
        self.find_twin()
        was = self.cv.paint if self.cv.paint.on else None
        self.cv.draft = []
        self.paint_mode(None)
        self.cv.load(img, Model(w.polys, w.size))
        for p in self.pages:
            mine = self.cfg.get(p.kind.suffix.lower(), {}).get(str(path))
            fs = search.find_all(path, p.kind.suffix)
            fs = [Path(mine)] + [f for f in fs if f != Path(mine)] if mine and Path(mine).exists() else fs
            self.set_map(p, None)
            if fs:
                self.load_map(p, fs[0], fs)
        if was and was.map:
            self.paint_mode(was)
        if not self.cv.search.map:
            self.a_sr_show.setChecked(False)
            self.cv.search.show = False
        self.on_pick()
        self.cv.setFocus()
        if not tis:
            if ask(self, tr('Karte'), tr('Die Kacheldatei {}.TIS wurde weder neben der WED noch im Mod-Ordner gefunden. Ohne sie bleibt der Hintergrund leer.', w.tis), tr('TIS auswählen'), tr('Ohne Karte weiter')) == 0:
                self.pick_tis()
        elif miss:
            tell(self, tr('Karte'), tr('Diese Dateien fehlen, ihre Kacheln bleiben schwarz:\n\n') + '\n'.join(miss[:15]), WARN)

    @staticmethod
    def read_map(w, tis=None):
        tis = tis if tis and Path(tis).exists() else tiles.find(w.path, w.tis + '.tis') if w.tis else None
        if not tis:
            return None, [], None
        try:
            return (*tiles.load_map(w, tis), tis)
        except OSError as e:
            raise EditorError(tr('Die Karte lässt sich nicht lesen: {}', e)) from None

    def pick_tis(self):
        f, _ = QFileDialog.getOpenFileName(self, tr('TIS zu dieser WED'), str(self.wed.path.parent), 'TIS (*.tis *.TIS)')
        if not f:
            return
        try:
            img, miss, _ = self.read_map(self.wed, f)
        except EditorError as x:
            return tell(self, tr('Karte'), str(x), WARN)
        self.cfg.setdefault('tis', {})[str(self.wed.path)] = f
        self.store()
        m, hidden, p = self.cv.walls, set(self.cv.hidden), [(p, p.map) for p in self.pages]
        self.paint_mode(None)
        if any(q.shapes.polys for q in self.pages) and not self.save():
            return
        self.cv.load(img, m)
        for q, old in p:
            q.load(old)
        self.cv.hidden |= hidden
        if miss:
            tell(self, tr('Karte'), tr('Diese Dateien fehlen, ihre Kacheln bleiben schwarz:\n\n') + '\n'.join(miss[:15]), WARN)

    @staticmethod
    def mtime(p):
        try:
            return p.stat().st_mtime_ns
        except OSError:
            return None

    def find_twin(self):
        """Zur Tag-WED die Nacht-WED und umgekehrt."""
        self.twin = None
        s = self.wed.path.stem
        for name in ([s[:-1]] if s[-1].lower() == 'n' else []) + [s + 'N']:
            f = next((x for x in self.wed.path.parent.iterdir() if x.name.lower() == name.lower() + '.wed'), None)
            try:
                t = Wed(f) if f else None
            except EditorError:
                t = None
            if t and t.size == self.wed.size:
                self.twin = t
                break
        t = self.twin
        self.c_twin.setVisible(bool(t))
        if t:
            same = t.polys == self.wed.polys
            self.c_twin.setText(tr('Auch in {} speichern', t.path.name))
            self.c_twin.setChecked(same)
            self.c_twin.setToolTip(tr('Die Wandpolygone beider Dateien sind gleich.') if same else
                                   tr('Achtung: {} hat bisher andere Wandpolygone. Mit Haken werden sie ersetzt.', t.path.name))

    def reload(self):
        if self.wed and self.maybe_save():
            z, o = self.cv.zoom, self.cv.off
            self.open(self.wed.path, True)
            self.cv.zoom, self.cv.off = z, o
            self.cv.refresh()

    def store(self):
        try:
            files.save_json(CFG, self.cfg)
        except OSError as e:
            self.say(tr('Einstellungen nicht gespeichert: {}', e))

    @staticmethod
    def show_manual():
        name = 'LIESMICH.txt' if lang.now == 'de' else 'README.txt'
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(__file__).resolve().with_name(name))))

    def about(self):
        tell(self, tr('Über Weditor'), tr(ABOUT, VERSION))

    def show_backups(self):
        d = files.config_dir() / 'sicherungen'
        d.mkdir(exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    # ------------------------------------------------ Speichern
    def save(self):
        if not self.wed:
            return True
        if self.cv.drag:
            return False
        if self.cv.draft:
            self.say(tr('Das Polygon ist noch offen. Mit Enter schließen oder mit Esc verwerfen.'))
            return False
        if self.cv.paint.busy:
            return False
        self.commit_fields()
        m, w = self.cv.walls, self.wed
        maps = [p for p in self.pages if p.dirty or p.light and p.on and p.map.bits != 8]     # 24 Bit wird immer zu 8 Bit
        twin = self.twin if self.twin and self.c_twin.isChecked() else None
        try:
            if twin:
                twin = Wed(twin.path)
            walls = m.dirty or bool(twin and twin.polys != m.polys)
            if not walls and not maps:
                self.say(tr('Keine Änderungen'))
                return True
            for p in maps:
                if p.stamp and self.mtime(p.map.path) != p.stamp and ask(
                        self, tr('Speichern'), tr('{} wurde seit dem Öffnen von einem anderen Programm geändert. Diese Änderungen gehen beim Speichern verloren.', p.map.path.name),
                        tr('Trotzdem speichern'), tr('Abbrechen')) == 1:
                    return False
            if walls and self.mtime(w.path) != self.stamp and ask(
                    self, tr('Speichern'), tr('{} wurde seit dem Öffnen von einem anderen Programm geändert. Der Editor ersetzt darin nur die Wandpolygone, alles andere bleibt wie in der neuen Datei.', w.path.name), tr('Trotzdem speichern'), tr('Abbrechen')) == 1:
                return False
            now = Wed(w.path) if walls else None
            if now and now.size != w.size:
                raise EditorError(tr('Die Kartengröße in der Datei hat sich geändert. Bitte neu einlesen (F5).'))
            out = [(x.path, x.checked(m.polys)) for x in ((now, twin) if walls else ()) if x]
            extra = [(p.map.path, p.map.data(p.cells)) for p in maps]
            out += extra
            for p, data in out:
                files.write_bytes(p, data)
            self.wed = Wed(w.path)
        except (EditorError, OSError) as x:
            tell(self, tr('Speichern'), tr('Nicht oder nicht vollständig gespeichert: {}', x), WARN)
            return False
        if walls:
            self.stamp = self.mtime(w.path)
            m.saved = list(m.polys)
        for p, (f, data) in zip(maps, extra):
            p.bake()                    # die Polygone haben ihren Dienst getan
            p.map.raw, p.map.saved = data, p.map.a.copy()
            if p.light:
                p.map.bits = 8
            p.stamp = self.mtime(f)
        self.on_change()
        self.say(tr('Gespeichert: ') + tr(' und ').join(p.name for p, _ in out), 8000)
        return True

    def maybe_save(self):
        self.commit_fields()
        open_ = bool(self.cv.draft)
        names = [self.wed.path.name] * self.cv.walls.dirty + [q.map.path.name for q in self.pages if q.dirty] if self.wed else []
        if not names and not open_:
            return True
        names = tr(' und ').join(names or [self.wed.path.name])
        r = ask(self, tr('Ungespeicherte Änderungen'), tr('Änderungen an {} speichern?', names) +
                (tr(' Ein noch offenes Polygon geht dabei verloren.') if open_ else ''), tr('Speichern'), tr('Verwerfen'), tr('Abbrechen'))
        if r == 0:
            self.cv.draft = []
            return self.save()
        return r == 1

    def set_language(self, code):
        """Das Fenster neu aufbauen, mit derselben Datei und demselben Ausschnitt."""
        if code == lang.now:
            return
        if self.cv.drag or self.cv.paint.busy or not self.maybe_save():
            for a in self.a_lang:
                a.setChecked(a.text() == lang.LANGS[lang.now])
            return
        self.cfg['lang'] = code
        self.store()
        self.leaving = True
        self.save_window()
        set_lang(code)
        app, cv = QApplication.instance(), self.cv
        new = app.win = Main()
        new.show()
        if self.wed:
            new.open(self.wed.path, True)
            q = new.cv.maps[cv.maps.index(cv.paint)]
            new.paint_mode(q if cv.paint.on and q.map else None)
            new.cv.zoom, new.cv.off, new.cv.fit_later = cv.zoom, cv.off, False
            new.cv.refresh()
        self.close()
        self.deleteLater()

    def closeEvent(self, e):
        if self.leaving:
            return e.accept()
        if not self.maybe_save():
            return e.ignore()
        self.save_window()
        e.accept()

    def save_window(self):
        s = self.settings()
        s.setValue('geometry', self.saveGeometry())
        s.setValue('state', self.saveState(1))
        s.sync()

    def dragEnterEvent(self, e):
        if any(u.toLocalFile().lower().endswith('.wed') for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.open(next(u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith('.wed')))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.cv.hold_space(False)

    # ------------------------------------------------ Bearbeiten
    def undo(self, back):
        cv = self.cv
        if cv.drag or cv.paint.busy:
            return
        if cv.paint.on:
            if cv.draft:
                return cv.back() if back else None
            return cv.paint.undo(back)
        if cv.drawing and cv.draft:
            return cv.back() if back else None
        if cv.m.undo(back):
            self.on_change()
            cv.refresh()

    def copy(self):
        if self.cv.m.sel:
            QApplication.clipboard().setText(self.cv.m.copy())
            n = len(self.cv.m.sel)
            self.say(tr('{} Polygone kopiert', n) if n > 1 else tr('Polygon kopiert'))

    def paste(self, at=None):
        cv = self.cv
        text = QApplication.clipboard().text()
        items = Model.readable(text)
        if items and Model.from_map(text) != cv.paint.on:       # zwischen Wand und Karte: Flags sind keine Farben
            items = [(cv.paint.color if cv.paint.on else 0, 255, v) for _, _, v in items]
        if not self.wed or not items or cv.drag:
            return self.say(tr('In der Zwischenablage liegt kein Polygon.')) if not items else None
        if cv.drawing:
            if cv.draft:
                return self.say(tr('Erst das offene Polygon schließen (Enter) oder verwerfen (Esc).'))
            cv.draw_mode(False)
        p = cv.mouse if cv.mouse is not None else cv.rect().center().toPointF()
        if not cv.paint.on:
            self.a_polys.setChecked(True)
            self.toggles()
        cv.do(lambda m: m.paste(items, at or cv.to_map(p)))

    def select_all(self):
        cv = self.cv
        if cv.drawing or cv.drag:
            return
        ps = cv.m.chosen()
        if len(ps) == 1 and len(cv.m.pts) < len(ps[0].pts) and cv.m.pts:     # Punkte gewählt: alle Punkte
            cv.m.select([ps[0].uid], [(ps[0].uid, i) for i in range(len(ps[0].pts))])
        else:
            cv.m.select([p.uid for p in cv.m.polys if cv.shown(p)])
        self.on_pick()
        cv.refresh()

    def flag(self, bit, c):
        c.setTristate(False)
        self.cv.do(lambda m: m.set_flag(bit, c.isChecked()))

    def toggle_shade(self):
        ps = self.cv.m.chosen()
        if ps and not self.cv.drag:
            on = not all(p.flags & SHADE for p in ps)
            self.cv.do(lambda m: m.set_flag(SHADE, on))

    def flags_typed(self):
        e = self.e_flags
        if e.text() and e.text() != (e.property('ist') or '') and self.cv.m.sel:
            self.cv.do(lambda m: m.set_flags(int(e.text())))
        else:
            e.undo_all()

    def xy_typed(self, k):
        e = self.e_xy[k]
        if e.text() and e.text() != (e.property('ist') or '') and self.cv.m.pts:
            self.cv.do(lambda m: m.set_xy(k, int(e.text())))
        else:
            e.undo_all()

    def commit_fields(self):
        """Eine getippte, noch nicht bestätigte Zahl übernehmen."""
        w = QApplication.focusWidget()
        if isinstance(w, Num):
            self.cv.setFocus()

    def context(self, pos, at):
        cv, m = self.cv, QMenu(self)
        if cv.drawing:
            m.addAction(tr('Polygon schließen\tDoppelklick'), cv.close_draft).setEnabled(len(cv.draft) > 2)
            m.addAction(tr('Letzten Punkt entfernen\tRück'), cv.back).setEnabled(bool(cv.draft))
            m.addAction(tr('Verwerfen\tEsc'), cv.escape)
            return m.exec(pos)
        has, h, p = bool(cv.m.sel), cv.hot, cv.paint
        if p.on and has:
            sub = m.addMenu(tr('Farbe zuweisen'))
            self.fill_colors(sub, p)
            m.addSeparator()
        m.addAction(tr('Kopieren\tStrg+C'), self.copy).setEnabled(has)
        m.addAction(tr('Hier einfügen\tStrg+V'), lambda: self.paste(at)).setEnabled(
            bool(Model.readable(QApplication.clipboard().text())))
        m.addAction(tr('Horizontal spiegeln\tM'), self.a_mx.trigger).setEnabled(has)
        m.addAction(tr('Vertikal spiegeln\tUmschalt+M'), self.a_my.trigger).setEnabled(has)
        if has and not p.on:
            m.addAction(tr('Weiß füllen\tW'), self.toggle_white)
        if h and h[0] == 'kante' and not p.on and not cv.m.get(h[1]).hover:
            m.addSeparator()
            m.addAction(tr('Diese Kante als Baseline setzen'), lambda: cv.do(lambda k: k.rebase(h[1], h[2]))).setEnabled(h[2] != 0)
        if has:
            m.addSeparator()
            n = len(cv.m.pts)
            m.addAction((tr('Punkte löschen') if n > 1 else tr('Punkt löschen') if n else
                         tr('Polygone löschen') if len(cv.m.sel) > 1 else tr('Polygon löschen')) + tr('\tEntf'), cv.remove)
        m.exec(pos)

    # ------------------------------------------------ Anzeige
    def toggles(self):
        cv = self.cv
        cv.show_polys, cv.show_numbers, cv.show_figure = (a.isChecked() for a in (self.a_polys, self.a_nums, self.a_fig))
        cv.shine = self.a_shine.isChecked()
        cv.clock.start() if cv.show_figure and cv.sprite else cv.clock.stop()
        cv.show_tiles, cv.show_missed, cv.show_mini = (a.isChecked() for a in (self.a_tiles, self.a_missed, self.a_mini))
        cv.refresh()

    def hide_all(self, what):
        cv = self.cv
        sel = set(cv.walls.sel)
        cv.hidden = {p.uid for p in cv.walls.polys if what == 'all' or what == 'sel' and p.uid not in sel}
        self.a_polys.setChecked(True)
        self.toggles()
        self.fill_list()

    def show_poly(self, uid, near=False):
        p = self.cv.walls.get(uid)
        if p and p.pts and (near or not self.cv.visible_box(p.box())):
            self.cv.go_to(p.box(), near)

    def list_picked(self):
        if self.loading or self.cv.drag:
            return
        if self.cv.drawing:
            self.cv.draw_mode(False)
        self.cv.walls.select([it.data(U) for it in self.lst.selectedItems()])
        if len(self.cv.walls.sel) == 1:
            self.show_poly(self.cv.walls.sel[0])
        self.on_pick()
        self.cv.refresh()

    def list_checked(self, it):
        if not self.loading:
            (self.cv.hidden.discard if it.checkState() == Qt.CheckState.Checked else self.cv.hidden.add)(it.data(U))
            self.cv.refresh()

    def fill_list(self):
        self.loading = True
        ps = self.cv.walls.polys
        while self.lst.count() > len(ps):
            self.lst.takeItem(self.lst.count() - 1)
        while self.lst.count() < len(ps):
            self.lst.addItem(QListWidgetItem())
        for i, p in enumerate(ps):
            it = self.lst.item(i)
            f = ', '.join(t for b, t, _ in FLAGS if p.flags & b)
            it.setText(tr('{}   {} Punkte', i, len(p.pts)) + (f'   {f}' if f else ''))
            it.setData(U, p.uid)
            it.setCheckState(Qt.CheckState.Unchecked if p.uid in self.cv.hidden else Qt.CheckState.Checked)
        self.l_list.setText(tr('Alle Polygone ({})', len(ps)))
        self.loading = False

    def on_change(self):
        m = self.cv.walls
        self.a_polys.setChecked(self.cv.show_polys)
        self.fill_list()
        dirty = m.dirty or any(p.dirty for p in self.pages)
        self.setWindowTitle((f'{self.wed.path.name}{" *" if dirty else ""} – ' if self.wed else '') + 'Weditor')
        for p, page in self.pages.items():
            if p.map:
                a = p.map
                t = tr('{}, {} × {} Zellen', a.path.name, a.a.shape[1], a.a.shape[0]) + (tr(', noch nicht gespeichert') if a.saved is None else '')
                if p.light and a.bits != 8:
                    t += tr(', {} Bit. Speichern macht daraus 8 Bit', a.bits)
                if p.more:
                    t += tr('. Achtung: Dieselbe Datei liegt auch in „{}“. Gespeichert wird nur die in „{}“.', '/'.join(p.more[0].parent.parts[-2:]),
                            '/'.join(a.path.parent.parts[-2:]))
                page.l_file.setText(t)
                page.l_file.setToolTip('\n'.join(str(x) for x in [a.path, *p.more]))
        self.on_pick()
        self.m_recent.clear()
        for x in self.cfg.get('recent', []):
            self.m_recent.addAction(x, lambda x=x: self.open(x))
        self.m_recent.setEnabled(bool(self.cfg.get('recent')))

    def on_pick(self):
        cv, m = self.cv, self.cv.walls
        has, ps, p = bool(self.wed), m.chosen(), cv.paint
        walls = has and not p.on and not cv.clean
        for a in (self.a_save, self.a_reload, self.a_tis, self.a_fit, self.a_one, self.a_paint, self.a_height, self.a_sr_show,
                  self.a_sr_open, self.a_sr_new, self.a_ht_open, self.a_ht_new, self.a_lm_open, self.a_lm_new, self.a_light, self.a_clean, self.a_tiles, self.a_missed):
            a.setEnabled(has)
        for a in (self.a_sel, self.a_draw):
            a.setEnabled(walls)
        for a in (self.a_paste, self.a_all):
            a.setEnabled(has and not cv.raster and not cv.clean and not (p.on and p.light))
        if p.on and len({s.flags for s in p.shapes.chosen()}) == 1:      # die Farbliste folgt dem gewählten Polygon
            i = p.shapes.chosen()[0].flags
            p.color = i if i in p.choices else height.pick(i)
        for t, a in self.a_tools.items():
            a.setEnabled(p.on and not cv.clean and not (t == SELECT and p.light))
            a.setChecked(t == p.tool)
        for t, a in self.a_modes.items():
            a.setEnabled(p.on and p.light and not cv.clean)
            a.setChecked(t == cv.light.mode)
        self.loading = True
        for q, page in self.pages.items():
            page.s_size.setValue(q.size)
            if q.light:
                top = max(q.color)
                if top:                         # Schwarz hat keinen Farbton, dann gilt der letzte
                    self.tone = [c / top for c in q.color]
                page.s_bright.setValue(top)
                page.s_soft.setValue(round(q.soft * 100))
                page.s_power.setValue(round(q.power * 100))
                self.soft_moved(q, round(q.soft * 100))
                self.power_moved(q, round(q.power * 100))
                self.show_color(q)
            else:
                page.colors.setCurrentRow(q.choices.index(q.color))
        self.loading = False
        for q, page in self.pages.items():
            self.size_moved(q, q.size)
            self.alpha_moved(q, page.s_alpha.value())
        self.panel.setEnabled(has and not cv.clean)
        self.a_undo.setEnabled(self.can_undo())
        self.a_redo.setEnabled(bool(p.future if p.on else m.redo_stack))
        for a in (self.a_copy, self.a_mx, self.a_my, self.a_del):
            a.setEnabled(bool(cv.m.sel) and not cv.clean)
        for a in (self.a_shade, self.a_white, self.b_white):
            a.setEnabled(bool(ps) and walls)
        self.b_white.setChecked(bool(ps) and all(q.uid in cv.white for q in ps))
        if not has:
            self.c_twin.hide()
        self.l_poly.setText(f'Polygon {m.number(ps[0].uid)}' if len(ps) == 1 else tr('{} Polygone', len(ps)) if ps else tr('Kein Polygon gewählt'))
        for bit, c in self.c_flags:
            n = sum(bool(p.flags & bit) for p in ps)
            c.setEnabled(bool(ps))
            c.setTristate(0 < n < len(ps))
            c.setCheckState(Qt.CheckState.PartiallyChecked if 0 < n < len(ps) else
                            Qt.CheckState.Checked if n else Qt.CheckState.Unchecked)
        fs = {p.flags for p in ps}
        self.e_flags.setEnabled(bool(ps))
        self.e_flags.put(fs.pop() if len(fs) == 1 else None, tr('verschieden') if fs else '')
        xy = [m.get(u).pts[i] for u, i in m.pts]
        n = next(iter(m.pts))[1] + 1 if len(xy) == 1 else 0
        self.l_pt.setText(tr('Punkt {}', n) + (' (Baseline)' if n < 3 else '') if n else tr('{} Punkte', len(xy)) if xy else tr('Kein Punkt gewählt'))
        for k, e in enumerate(self.e_xy):
            v = {q[k] for q in xy}
            e.setEnabled(bool(xy))
            e.put(v.pop() if len(v) == 1 else None, tr('verschieden') if v else '')
        self.loading = True
        sel = set(m.sel)
        for i in range(self.lst.count()):
            it = self.lst.item(i)
            on = it.data(U) in sel
            if it.isSelected() != on:
                it.setSelected(on)
        self.loading = False
        if len(sel) == 1 and not self.lst.hasFocus():
            self.lst.scrollToItem(self.lst.item(m.number(m.sel[0])))
        self.on_move()

    def can_undo(self):
        cv, p = self.cv, self.cv.paint
        return bool(p.past if p.on else cv.walls.undo_stack) or bool(cv.draft)

    def move_light(self):
        p, c, cv = self.cv.paint, self.cv.paint.here(), self.cv
        self.l_info.setText({
            BRUSH: tr('Umschalt + Mausrad: Pinselgröße. Strg + Mausrad: weicher Rand. Rechtsklick: Farbe aufnehmen, mit Alt aus der Area.'),
            FILL: tr('Klick füllt die Fläche mit ähnlicher Farbe. Rechtsklick: Farbe aufnehmen, mit Alt aus der Area.'),
            POLY: tr('{} Punkte. Doppelklick, Enter oder Klick auf den ersten Punkt schließt, Rück nimmt den letzten zurück.', len(cv.draft))
            if cv.draft else tr('Umriss klicken. Er wird sofort gefüllt, mit so weichem Rand wie beim Pinsel. Esc: zurück zum Pinsel.')}[p.tool])
        t = tr('RGB {}, {}, {}     Zelle {}, {}     ', *map(int, p.map.a[c[1], c[0]]), *c) if c else ''
        self.l_pos.setText(f'{t}{self.tile_text()}{round(cv.zoom * 100)} %')

    def move_search(self):
        p, c = self.cv.paint, self.cv.paint.here()
        self.l_info.setText({
            BRUSH: tr('Umschalt + Klick: gerade Linie. Umschalt + Mausrad: Pinselgröße. Rechtsklick: Farbe aufnehmen.'),
            FILL: tr('Klick füllt die zusammenhängende Fläche. Rechtsklick: Farbe aufnehmen.'),
            SELECT: tr('Polygon wählen, dann rechts die Farbe. Punkte, Kanten und Flächen lassen sich ziehen. Beim Speichern gehen die Polygone in der Karte auf.'),
            POLY: tr('{} Punkte. Doppelklick, Enter oder Klick auf den ersten Punkt schließt, Rück nimmt den letzten zurück.', len(self.cv.draft))
            if self.cv.draft else tr('Umriss Punkt für Punkt klicken. Danach fragt der Weditor nach der Farbe.')}[p.tool])
        t = ''
        if c:
            i = int(p.cells[c[1], c[0]])
            name = tr('{} Pixel', f'{height.OFFSET[i]:+d}') if p.high else f'{i} - {search.KINDS[i][0]}'
            t = tr('{}     Zelle {}, {}     ', name, c[0], c[1])
        self.l_pos.setText(f'{t}{self.tile_text()}{round(self.cv.zoom * 100)} %')

    def tile_text(self):
        cv = self.cv
        if not cv.show_tiles or cv.mouse is None:
            return ''
        x, y = cv.to_map(cv.mouse)
        c, r = min(self.wed.w - 1, x // 64), min(self.wed.h - 1, y // 64)
        return tr('Tile {} (Spalte {}, Zeile {})     ', r * self.wed.w + c, c, r)

    def on_move(self):
        cv = self.cv
        if not self.wed:
            return
        if cv.clean:
            self.a_undo.setEnabled(self.can_undo())
            rgb = cv.light.at(*cv.to_map(cv.mouse)) if cv.mouse is not None and cv.light.map else None
            self.l_info.setText(tr('Vorschau: Die Maus führt die Figur, ziehen bewegt die Karte. U oder Esc: beenden.'))
            return self.l_pos.setText((tr('Licht {}, {}, {}     ', *rgb) if rgb else '') + f'{round(cv.zoom * 100)} %')
        if cv.paint.on:
            self.a_undo.setEnabled(self.can_undo())
            return self.move_light() if cv.paint.light else self.move_search()
        self.a_undo.setEnabled(self.can_undo())
        if cv.drag and cv.drag['live'] and cv.drag['kind'] == 'move' and len(cv.m.pts) == 1:
            u, i = next(iter(cv.m.pts))
            for e, v in zip(self.e_xy, cv.m.get(u).pts[i]):
                e.put(v)
        t = (tr('{} Punkte. Doppelklick, Enter oder Klick auf den ersten Punkt schließt, Rück nimmt den letzten zurück.', len(cv.draft)) if cv.draft else
             tr('Punkte setzen. Die ersten beiden bilden die Baseline.')) if cv.drawing else \
            tr('Leertaste und linke Maustaste: Karte bewegen. N: neues Polygon.') if not cv.m.sel else \
            tr('Pfeiltasten: 1 Pixel, mit Umschalt 10. Tab: nächster Punkt. Klick auf eine Kante: neuer Punkt.')
        if cv.show_missed and cv.m.sel and not cv.drawing:
            n = sum(len(cv.skipped(p)) for p in cv.m.chosen())
            t = tr('Overlay-Prüfung: Von DLTCEP ausgelassene Tiles: {}. Dort einen Punkt auf die Kante setzen.', n) if n else \
                tr('Overlay-Prüfung: DLTCEP erfasst alle Tiles.')
        self.l_info.setText(t)
        pos = '{}, {}     '.format(*cv.to_map(cv.mouse)) if cv.mouse is not None else ''
        self.l_pos.setText(f'{pos}{self.tile_text()}{round(cv.zoom * 100)} %')


def set_lang(code):
    """Sprache wählen; auch Qt nennt die Tasten dann Strg oder Ctrl."""
    lang.choose(code)
    app = QApplication.instance()
    if getattr(app, 'qt_tr', None):
        app.removeTranslator(app.qt_tr)
    app.qt_tr = QTranslator()
    if lang.now == 'de' and app.qt_tr.load('qtbase_de', QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(app.qt_tr)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Weditor')
    theme(app)
    set_lang(files.load_json(CFG, {}).get('lang') or ('de' if QLocale.system().language() == QLocale.Language.German else 'en'))
    app.win = Main()

    def crash(t, v, tb):
        text = ''.join(traceback.format_exception(t, v, tb))
        sys.stderr and sys.stderr.write(text)
        log = files.config_dir() / 'wededitor-fehler.txt'
        try:
            with open(log, 'a', encoding='utf-8') as f:
                f.write(f'{datetime.datetime.now()} Version {VERSION}\n{text}\n')
        except OSError:
            pass
        tell(app.win, tr('Fehler im Weditor'), tr('{}\n\nDeine Dateien sind unverändert, solange du nicht speicherst. Einzelheiten stehen in\n{}', v, log), QMessageBox.Icon.Critical)
    sys.excepthook = crash
    app.win.show()
    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        app.win.open(sys.argv[1])
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
