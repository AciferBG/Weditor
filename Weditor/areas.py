"""Liste aller WEDs einer Mod mit der Anzahl ihrer Wallgroups. Gelesen wird nur der Anfang jeder Datei."""
import struct
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from lang import tr
from tiles import walk

U = Qt.ItemDataRole.UserRole
RED = QColor('#ff6b5e')


def count(path):
    """Anzahl der Wandpolygone oder None, wenn es keine lesbare WED ist."""
    try:
        with open(path, 'rb') as f:
            h = f.read(24)
            if h[:8] != b'WED V1.3':
                return None
            f.seek(struct.unpack_from('<I', h, 20)[0])
            return struct.unpack('<I', f.read(4))[0]
    except (OSError, struct.error):
        return None


def mod_root(wed):
    """Der nächste Ordner über der WED, in dem eine tp2 liegt; sonst der Ordner der WED."""
    here = Path(wed).resolve().parent
    below = here
    for p in [here, *list(here.parents)[:4]]:
        if any(p.glob('[cC][hH][iI][tT][iI][nN].[kK][eE][yY]')):       # Spielordner: nur den Ordner der Mod darunter nehmen
            return below
        below = p
        if p != p.parent and any(p.glob('*.[tT][pP]2')):
            return p
    return here


def scan(root):
    return sorted((Path(d) / f for f, d in walk(root) if f.lower().endswith('.wed')), key=lambda p: (p.name.lower(), str(p)))


class Row(QTreeWidgetItem):
    def __lt__(self, other):
        c = self.treeWidget().sortColumn()
        a, b = ((x.data(1, U), x.text(0).lower()) if c == 1 else (x.text(c).lower(), x.text(0).lower()) for x in (self, other))
        return a < b


class Areas(QDialog):
    """Rückgabe über self.path."""

    def __init__(self, parent, root, now, skip):
        super().__init__(parent)
        self.root, self.now, self.skip, self.path, self.other = Path(root), now, set(skip), None, False
        self.setWindowTitle(tr('Areas'))
        self.resize(760, 640)
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.l_root = QLabel(objectName='soft')
        b = QPushButton(tr('Anderer Ordner …'))
        b.setAutoDefault(False)
        b.clicked.connect(self.pick_root)
        h.addWidget(self.l_root, 1)
        h.addWidget(b)
        v.addLayout(h)
        h = QHBoxLayout()
        self.e_find = QLineEdit(placeholderText=tr('Suchen'), clearButtonEnabled=True)
        self.e_find.textChanged.connect(self.sift)
        self.c_open = QCheckBox(tr('Nur ohne Wallgroups'))
        self.c_open.toggled.connect(self.sift)
        h.addWidget(self.e_find, 1)
        h.addWidget(self.c_open)
        v.addLayout(h)
        self.t = QTreeWidget(rootIsDecorated=False, uniformRowHeights=True)
        self.t.setHeaderLabels([tr('Area'), tr('Wallgroups'), tr('Braucht keine'), tr('Ordner')])
        self.t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.t.header().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.t.header().setSectionsClickable(True)
        self.t.itemDoubleClicked.connect(lambda it, c: c != 2 and self.accept())
        self.t.itemChanged.connect(self.ticked)
        self.t.itemSelectionChanged.connect(lambda: self.b_open.setEnabled(bool(self.t.selectedItems())))
        v.addWidget(self.t, 1)
        h = QHBoxLayout()
        self.l_sum = QLabel(objectName='soft')
        self.b_open = QPushButton(tr('Öffnen'), objectName='primary', default=True)
        self.b_open.clicked.connect(self.accept)
        b = QPushButton(tr('Abbrechen'))
        b.setAutoDefault(False)
        b.clicked.connect(self.reject)
        h.addWidget(self.l_sum, 1)
        f = QPushButton(tr('Einzelne Datei …'), toolTip=tr('Eine WED über das Fenster von Windows wählen'))
        f.setAutoDefault(False)
        f.clicked.connect(self.single)
        h.addWidget(f)
        h.addWidget(b)
        h.addWidget(self.b_open)
        v.addLayout(h)
        self.fill()

    def single(self):
        self.other = True
        self.reject()

    def pick_root(self):
        d = QFileDialog.getExistingDirectory(self, tr('Ordner der Mod'), str(self.root))
        if d:
            self.root = Path(d)
            self.fill()

    def fill(self):
        self.l_root.setText(str(self.root))
        self.busy = True
        self.t.setSortingEnabled(False)
        self.t.clear()
        here = None
        for p in scan(self.root):
            n = count(p)
            if n is None:
                continue
            it = Row([p.stem, str(n), '', '' if p.parent == self.root else str(p.parent.relative_to(self.root))])
            it.setData(0, U, str(p))
            it.setData(1, U, n)
            it.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
            it.setToolTip(0, str(p))
            if not n:
                it.setCheckState(2, Qt.CheckState.Checked if str(p) in self.skip else Qt.CheckState.Unchecked)
                it.setToolTip(2, tr('Anhaken, wenn diese Area keine Wallgroups braucht'))
            if self.now and p == Path(self.now):
                here = it
                f = it.font(0)
                f.setBold(True)
                it.setFont(0, f)
            self.t.addTopLevelItem(it)
            self.paint(it)
        self.busy = False
        self.t.setSortingEnabled(True)
        self.t.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.sift()
        here = here or self.t.topLevelItem(0)
        if here:
            self.t.setCurrentItem(here)
            self.t.scrollToItem(here)
        self.b_open.setEnabled(bool(here))
        self.t.setFocus()

    @staticmethod
    def paint(it):
        """Rot: Hier fehlen noch Wallgroups."""
        todo = not it.data(1, U) and it.checkState(2) != Qt.CheckState.Checked
        for c in range(2):
            it.setForeground(c, RED if todo else QColor('#e6ebe7' if it.data(1, U) else '#8a978f'))

    def ticked(self, it, c):
        if self.busy or c != 2:
            return
        self.busy = True
        (self.skip.add if it.checkState(2) == Qt.CheckState.Checked else self.skip.discard)(it.data(0, U))
        self.paint(it)
        self.busy = False
        self.sift()

    def sift(self, *_):
        t, todo, n = self.e_find.text().lower(), 0, self.t.topLevelItemCount()
        for i in range(n):
            it = self.t.topLevelItem(i)
            bare = not it.data(1, U) and it.checkState(2) != Qt.CheckState.Checked
            todo += bare
            it.setHidden(t not in it.text(0).lower() or self.c_open.isChecked() and not bare)
        self.l_sum.setText(tr('{} Areas, davon {} noch ohne Wallgroups', n, todo) if n else tr('In diesem Ordner liegt keine WED.'))

    def accept(self):
        its = [i for i in self.t.selectedItems() if not i.isHidden()]
        if its:
            self.path = its[0].data(0, U)
            super().accept()
