"""Aussehen und Meldungen, wie in den anderen Editoren."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QMessageBox

QSS = '''
* { font-size: 14px; }
QMainWindow, QDialog, QMessageBox { background: #101513; color: #e6ebe7; }
QWidget { color: #e6ebe7; }
QToolBar { background: #1b2320; border: 0; spacing: 6px; padding: 6px 10px; }
QMenuBar { background: #26302c; } QMenuBar::item { padding: 6px 10px; background: transparent; }
QMenuBar::item:selected, QMenu::item:selected { background: #414b86; }
QMenu { background: #222c28; border: 1px solid #46554e; padding: 4px; } QMenu::item { padding: 6px 22px; }
QMenu::item:disabled { color: #8a978f; } QMenu::separator { height: 1px; background: #46554e; margin: 4px; }
QStatusBar { background: #1b2320; color: #c9d2cc; } QStatusBar::item { border: 0; }
QDockWidget { font-weight: 600; } QDockWidget::title { background: #26302c; padding: 7px 10px; }
QDockWidget > QWidget { background: #171d1b; }
QMainWindow::separator { background: #35423c; width: 4px; height: 4px; }
QPushButton, QToolButton { background: #222c28; border: 1px solid #46554e; border-radius: 4px; padding: 6px 12px; }
QPushButton:hover, QToolButton:hover { background: #2e3a35; }
QToolBar QToolButton { padding: 6px 7px; }
QToolButton:checked { background: #414b86; border-color: #7884d4; }
QPushButton:disabled, QToolButton:disabled { color: #6d7a72; border-color: #35423c; }
#primary { background: #5c68b8; border-color: #5c68b8; color: #fff; font-weight: 600; } #primary:hover { background: #6a77cc; }
#primary:disabled { background: #2a3040; border-color: #46554e; color: #8a978f; }
QLineEdit, QListWidget, QTreeWidget { background: #141a18; border: 1px solid #46554e; border-radius: 4px; padding: 5px;
  selection-background-color: #5c68b8; }
QLineEdit:focus, QListWidget:focus { border-color: #7884d4; }
QLineEdit:disabled { color: #6d7a72; border-color: #35423c; }
QListWidget, QTreeWidget { background: #101513; } QListWidget::item, QTreeWidget::item { padding: 3px; }
QHeaderView::section { background: #26302c; border: 0; border-right: 1px solid #46554e; padding: 6px 10px; }
QListWidget::item:selected { background: #414b86; color: #fff; }
QToolTip { background: #26302c; color: #e6ebe7; border: 1px solid #46554e; }
QScrollBar { background: #171d1b; border: 0; } QScrollBar:vertical { width: 11px; } QScrollBar:horizontal { height: 11px; }
QScrollBar::handle { background: #46554e; border-radius: 4px; margin: 2px; min-height: 28px; min-width: 28px; }
QScrollBar::handle:hover { background: #5a6a62; } QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QCheckBox { spacing: 8px; } QCheckBox:disabled { color: #6d7a72; }
QCheckBox::indicator, QListWidget::indicator, QTreeWidget::indicator { width: 15px; height: 15px; border: 1px solid #7d8c84; border-radius: 3px; background: #141a18; }
QCheckBox::indicator:checked, QListWidget::indicator:checked, QTreeWidget::indicator:checked { background: #7884d4; border-color: #b9c1f2; }
QCheckBox::indicator:indeterminate { background: #46554e; } QCheckBox::indicator:disabled { border-color: #46554e; }
#section { color: #f0c674; font-weight: 600; font-size: 16px; } #soft { color: #a9b6ae; font-size: 13px; }
'''


def icon(name):
    """Kleine Zeichen für die Werkzeugleiste: undo, redo, fit."""
    out = QIcon()
    for mode, color in ((QIcon.Mode.Normal, '#e6ebe7'), (QIcon.Mode.Disabled, '#6d7a72')):
        pm = QPixmap(40, 40)
        pm.fill(Qt.GlobalColor.transparent)
        g = QPainter(pm)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.setPen(QPen(QColor(color), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p = QPainterPath()
        if name == 'fit':
            for x, y, dx, dy in ((6, 6, 9, 9), (34, 6, -9, 9), (6, 34, 9, -9), (34, 34, -9, -9)):
                p.moveTo(x + dx, y)
                p.lineTo(x, y)
                p.lineTo(x, y + dy)
        else:
            if name == 'redo':
                g.translate(40, 0)
                g.scale(-1, 1)
            p.moveTo(14, 6)
            p.lineTo(6, 14)
            p.lineTo(14, 22)
            p.moveTo(6, 14)
            p.lineTo(23, 14)
            p.cubicTo(38, 14, 38, 34, 23, 34)
            p.lineTo(12, 34)
        g.drawPath(p)
        g.end()
        out.addPixmap(pm, mode)
    return out


def theme(app):
    app.setStyle('Fusion')
    p, R = QPalette(), QPalette.ColorRole
    for role, c in ((R.Window, '#171d1b'), (R.Base, '#101513'), (R.AlternateBase, '#171d1b'), (R.Button, '#222c28'),
                    (R.Text, '#e6ebe7'), (R.WindowText, '#e6ebe7'), (R.ButtonText, '#e6ebe7'), (R.Highlight, '#5c68b8'),
                    (R.HighlightedText, '#ffffff'), (R.PlaceholderText, '#8a978f'), (R.ToolTipBase, '#26302c'),
                    (R.ToolTipText, '#e6ebe7'), (R.Link, '#b9c1f2')):
        p.setColor(role, QColor(c))
    app.setPalette(p)
    app.setStyleSheet(QSS)


def ask(parent, title, text, *buttons, icon=QMessageBox.Icon.Question):
    """Gibt die Nummer des gedrückten Knopfs zurück, bei Esc die letzte."""
    box = QMessageBox(icon, title, text, parent=parent)
    box.setTextFormat(Qt.TextFormat.PlainText)
    bs = [box.addButton(b, QMessageBox.ButtonRole.AcceptRole if i < len(buttons) - 1
                        else QMessageBox.ButtonRole.RejectRole) for i, b in enumerate(buttons)]
    box.setEscapeButton(bs[-1])
    box.setDefaultButton(bs[0])
    box.exec()
    return bs.index(box.clickedButton()) if box.clickedButton() in bs else len(bs) - 1


def tell(parent, title, text, icon=QMessageBox.Icon.Information):
    ask(parent, title, text, 'OK', icon=icon)
