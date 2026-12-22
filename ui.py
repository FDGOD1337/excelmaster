"""Small Qt controls and theme shared by the desktop tools."""

import os
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSettings, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from scaling import (
    dimensions,
    pixels,
    style,
    layout_scale,
    scroll_view,
    factor,
    available,
    CanvasLayout,
)

ROOT = Path(__file__).resolve().parent
PATHS = {
    "gear": "M10 2h4l.6 2.7 2 .9L19 4l2 3.5-2 2 .2 2.3 2.8 1-.8 3.6-2.9.1-1.5 1.9.4 2.3-3.6 1.1-1.5-2h-2l-1.7 2-3.2-1.5.6-2.7-1.5-1.7-2.4-.1-.8-3.6 2.6-1 .4-2.1-1.7-2 2.3-3L7.1 5.5l2.2-.8zM15.3 12a3.3 3.3 0 1 1-6.6 0 3.3 3.3 0 1 1 6.6 0",
    "minus": "M5 12h14",
    "info": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6M12 7v.2",
    "help": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2.2c-1.5 1-2 1-2 2.8M12 17v.2",
    "moon": "M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5",
    "folder": "M2 7V5a1 1 0 0 1 1-1h6l3 3h9v2M2 7v12h18l2-9H5L2 19",
    "file": "M5 3h9l5 5v13H5zM14 3v6h5M9 13h6M9 17h4",
    "grid": "M3 4h18v16H3zM3 9h18M9 9v11M3 14h18",
    "save": "M4 4h13l3 3v13H4zM8 4v6h8V4M8 20v-6h8v6",
    "check": "M4 12l5 5L20 6",
    "right": "M9 5l7 7-7 7",
    "left": "M15 5l-7 7 7 7",
    "plus": "M5 12h14M12 5v14",
    "play": "M7 4l13 8-13 8z",
    "reload": "M20 10A8 8 0 1 0 19 16M20 4v6h-6",
    "picture": "M3 4h18v16H3zM3 17l6-6 4 4 3-3 5 5M16 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0",
    "swap": "M3 7h17l-4-4m5 14H4l4 4",
    "open": "M12 5H4v15h15v-8M10 14L21 3M14 3h7v7",
    "lock": "M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3M12 14v3",
    "alert": "M12 3L2 20h20ZM12 9v4m0 3v.1",
    "calendar": "M3 5h18v16H3zM7 3v4M17 3v4M3 10h18M8 15l3 3 5-5",
}


def icon(name, color, size=18):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)


def label(text="", kind=""):
    widget = QLabel()
    widget.setTextFormat(Qt.PlainText)
    widget.setText(str(text))
    widget.setObjectName(kind)
    return widget


def box(horizontal=False, kind="", margin=0, gap=10):
    widget = QFrame()
    widget.setObjectName(kind)
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(widget)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(gap)
    return widget, layout


def button(text, slot, kind="", symbol=""):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    dimensions(b, min_height=36)
    b.setProperty("symbol", symbol)
    b.clicked.connect(lambda checked=False: slot())
    return b


def palette(dark, accents):
    accent, hover, soft, ink = accents[4:] if dark else accents[:4]
    if dark:
        base = ("#12171F", "#1B222D", "#232D3B", "#354152", "#EFF4FA", "#A8B6C9", "#293545")
        tones = {
            "ok": ("#183E38", "#7AE2BB"),
            "warn": ("#49331E", "#FFC07A"),
            "info": ("#1D3856", "#97C8FF"),
            "bad": ("#492733", "#FF9CA9"),
        }
    else:
        base = ("#F3F6FA", "#FFFFFF", "#F6F8FB", "#DFE5EE", "#182439", "#617087", "#EBF0F7")
        tones = {
            "ok": ("#E3F7ED", "#107652"),
            "warn": ("#FFF2DD", "#A3530A"),
            "info": ("#E9F1FF", "#265CC0"),
            "bad": ("#FDE8EA", "#B82F4A"),
        }
    bg, panel, field, line, fg, muted, faint = base
    tones.update(neutral=(faint, muted), accent=(soft, accent))
    return dict(
        bg=bg,
        panel=panel,
        field=field,
        line=line,
        fg=fg,
        muted=muted,
        faint=faint,
        accent=accent,
        hover=hover,
        soft=soft,
        ink=ink,
        tones=tones,
    )


def stylesheet(c):
    return """
    QWidget { color:%(fg)s; background:transparent; font-size:14px; }
    QMainWindow, QDialog, QMessageBox, QWidget#canvas { background:%(bg)s; }
    QFrame#bar { background:%(panel)s; border-bottom:1px solid %(line)s; }
    QFrame#card { background:%(panel)s; border:1px solid %(line)s; border-radius:16px; }
    QFrame#sub { background:%(field)s; border-radius:10px; }
    QFrame#tint, QLabel#tile { background:%(soft)s; border-radius:10px; }
    QLabel#brand { font-size:20px; font-weight:700; }
    QLabel#title { font-size:23px; font-weight:700; }
    QLabel#heading { font-size:17px; font-weight:650; }
    QLabel#field { font-weight:600; font-size:13px; }
    QLabel#muted { color:%(muted)s; font-size:13px; }
    QLabel#small { color:%(muted)s; font-size:12px; }
    QLabel#metric { font-size:22px; font-weight:650; }
    QLabel#tag { color:%(accent)s; background:%(soft)s; border-radius:7px;
                 padding:5px 9px; font-size:12px; font-weight:600; }
    QLabel#rule { background:%(line)s; }
    QPushButton { padding:0 13px; border:1px solid %(line)s; border-radius:9px;
                  background:%(panel)s; font-weight:600; font-size:13px; }
    QPushButton:hover { background:%(field)s; border-color:%(muted)s; }
    QPushButton#primary { color:%(ink)s; background:%(accent)s; border:none; }
    QPushButton#primary:hover { background:%(hover)s; }
    QPushButton#subtle { color:%(accent)s; background:%(soft)s; border:1px solid %(soft)s; }
    QPushButton#subtle:hover { border-color:%(accent)s; }
    QPushButton#square { padding:0; }
    QPushButton#tab { border:none; background:transparent; color:%(muted)s; }
    QPushButton#tab:hover { background:%(faint)s; }
    QPushButton#tab:checked { background:%(soft)s; color:%(accent)s; }
    QPushButton#day { background:%(field)s; border:1px solid %(field)s; }
    QPushButton#day:hover { border-color:%(accent)s; }
    QPushButton#day:checked { background:%(accent)s; color:%(ink)s; }
    QPushButton#drop { text-align:left; padding:0 10px; font-weight:500;
                      background:%(field)s; color:%(muted)s; border:1px dashed %(line)s; }
    QPushButton#drop[filled="true"] { color:%(fg)s; border:1px solid %(line)s; }
    QPushButton#drop:hover, QPushButton#drop[over="true"] { background:%(soft)s; border:1px dashed %(accent)s; }
    QPushButton:disabled, QPushButton#primary:disabled { background:%(faint)s; color:%(muted)s; }
    QPushButton:focus, QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border:1px solid %(accent)s; }
    QLineEdit, QComboBox, QSpinBox, QDateEdit, QTimeEdit { background:%(field)s; padding:6px 9px;
                 selection-background-color:%(accent)s; selection-color:%(ink)s;
                 border:1px solid %(line)s; border-radius:8px; min-height:23px; }
    QComboBox::drop-down { border:0; width:25px; }
    QComboBox QAbstractItemView, QCalendarWidget QWidget { background:%(panel)s; color:%(fg)s; }
    QTableView { border:0; background:%(panel)s; gridline-color:%(line)s; outline:none;
                 selection-background-color:%(soft)s; selection-color:%(fg)s; font-size:13px; }
    QTableView::item { border-bottom:1px solid %(line)s; padding:0 6px; }
    QTableView::item:hover { background:%(field)s; }
    QHeaderView, QHeaderView::section { background:%(field)s; border:0; color:%(muted)s;
                 padding:0 6px; font-size:12px; font-weight:600; }
    QScrollArea { border:none; }
    QScrollBar:vertical { width:9px; background:transparent; }
    QScrollBar:horizontal { height:9px; background:transparent; }
    QScrollBar::handle { background:%(line)s; border-radius:4px; min-height:24px; min-width:24px; }
    QScrollBar::add-line, QScrollBar::sub-line { height:0; width:0; }
    QScrollBar::add-page, QScrollBar::sub-page { background:transparent; }
    QProgressBar { border:none; background:%(faint)s; border-radius:3px; }
    QProgressBar::chunk { background:%(accent)s; border-radius:3px; }
    QToolTip { color:%(fg)s; background:%(panel)s; border:1px solid %(line)s; padding:4px; }
    """ % c


class Rows(QAbstractTableModel):
    def __init__(self, headers, rows, right, parent):
        super().__init__(parent)
        self.headings, self.rows, self.right = headers, rows, right

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headings)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        value = self.rows[index.row()][index.column()]
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return str(value[0] if isinstance(value, tuple) else value)
        if role == Qt.UserRole and isinstance(value, tuple):
            return value[1]
        if role == Qt.TextAlignmentRole and index.column() in self.right:
            return Qt.AlignRight | Qt.AlignVCenter
        return None

    def headerData(self, i, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.headings[i]
        if role == Qt.TextAlignmentRole:
            return (Qt.AlignRight if i in self.right else Qt.AlignLeft) | Qt.AlignVCenter
        return None


class Badges(QStyledItemDelegate):
    def paint(self, painter, option, index):
        tone = index.data(Qt.UserRole)
        if not tone:
            return super().paint(painter, option, index)
        painter.save()
        colors = self.parent().window().colors
        bg, fg = colors["tones"][tone]
        rect = option.rect
        if self.parent().selectionModel().isRowSelected(index.row()):
            painter.fillRect(rect, QColor(colors["soft"]))
        painter.setPen(QColor(colors["line"]))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        painter.setRenderHint(QPainter.Antialiasing)
        font = QFont(option.font)
        scale = self.parent().scale
        font.setPixelSize(pixels(12, scale))
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        width = max(4, rect.width() - pixels(24, scale))
        text = painter.fontMetrics().elidedText(index.data(), Qt.ElideRight, width)
        pill = rect.adjusted(pixels(5, scale), 0, -pixels(3, scale), 0)
        pill.setWidth(
            min(
                width + pixels(16, scale),
                painter.fontMetrics().horizontalAdvance(text) + pixels(16, scale),
            )
        )
        pill.setTop(rect.center().y() - pixels(11, scale))
        pill.setHeight(pixels(24, scale))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(bg))
        painter.drawRoundedRect(pill, pixels(7, scale), pixels(7, scale))
        painter.setPen(QColor(fg))
        painter.drawText(pill, Qt.AlignCenter, text)
        painter.restore()


class Grid(QTableView):
    def __init__(self):
        super().__init__()
        self.setItemDelegate(Badges(self))
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(43)
        self.horizontalHeader().setFixedHeight(35)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setMinimumSectionSize(82)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.widths = []
        self.scale = 1
        self.setMinimumHeight(85)

    def rescale(self, scale):
        self.scale = scale
        self.setMinimumHeight(pixels(85, scale))
        self.horizontalHeader().setMinimumSectionSize(pixels(82, scale))
        self.horizontalHeader().setFixedHeight(pixels(35, scale))
        self.verticalHeader().setMinimumSectionSize(pixels(24, scale))
        for i, width in enumerate(self.widths):
            if width:
                self.setColumnWidth(i, pixels(width, scale))

    def fill(self, headers, rows, widths, right=()):
        old = self.model()
        self.setModel(Rows(headers, rows, right, self))
        if old is not None:
            old.deleteLater()
        self.widths = widths
        for i, width in enumerate(widths):
            mode = QHeaderView.Fixed if width else QHeaderView.Stretch
            self.horizontalHeader().setSectionResizeMode(i, mode)
            if width:
                self.setColumnWidth(i, pixels(width, self.scale))
        self.scrollToTop()


class Base(QMainWindow):
    has_table = True
    has_files = False

    def __init__(self, name, title, accents, test=False):
        super().__init__()
        self.setWindowTitle(name + "  ·  " + title)
        self.setWindowIcon(QIcon(str(ROOT / "assets" / "app.ico")))
        self.accents = accents
        self.settings = None if test else QSettings("IlyaKarpov", name)
        from preferences import read_options, use_dark, ZoomChoice

        self.product, self.description = name, title
        self.options = read_options(self)
        self.dark = use_dark(self.options["theme"])
        self.scale = factor(self.options["zoom"])
        self.colors = palette(self.dark, accents)
        page = QWidget()
        page.setObjectName("canvas")
        layout = CanvasLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.canvas = page
        self.view = scroll_view(page)
        self.setCentralWidget(self.view)
        bar, self.bar = box(True, "bar", gap=12)
        self.bar.setContentsMargins(23, 12, 23, 12)
        logo = label()
        logo.logo_size = 36
        self.bar.addWidget(logo)
        self.bar.addWidget(label(name, "brand"))
        rule = label("", "rule")
        dimensions(rule, width=1, height=22)
        self.bar.addWidget(rule)
        self.bar.addWidget(label(title, "muted"))
        self.bar.addStretch()
        self.theme = button("", self.toggle, "square")
        dimensions(self.theme, width=36, height=36)
        self.gear = button("", self.show_options, "square", "gear")
        dimensions(self.gear, width=36, height=36)
        self.gear.setAccessibleName("Настройки")
        self.gear.setToolTip("Настройки и справка (Ctrl+,)")
        self.zoom_choice = ZoomChoice(self)
        self.bar.addWidget(self.zoom_choice)
        self.bar.addWidget(self.theme)
        self.bar.addWidget(self.gear)
        layout.addWidget(bar)
        main, self.body = box(margin=20, gap=14)
        layout.addWidget(main, 1)
        self.resize(1080, 680)

    def toggle(self):
        from preferences import persist

        persist(self, {**self.options, "theme": "Светлая" if self.dark else "Тёмная"})

    def system_theme_changed(self, scheme):
        if self.options["theme"] == "Как в системе":
            self.dark = scheme == Qt.ColorScheme.Dark
            self.restyle()

    def show_options(self, page=0):
        from preferences import Preferences

        if getattr(self, "busy", False) and page != 2:
            self.notify("Дождитесь завершения обработки, чтобы изменить настройки.")
            return
        dialog = Preferences(self, page)
        dialog.exec()
        dialog.deleteLater()

    def validate_presets(self, values):
        pass

    def apply_options(self, previous):
        if self.has_table:
            header = self.table.verticalHeader()
            if not hasattr(self, "line_height"):
                self.line_height = header.defaultSectionSize()
            size = {"Обычная": self.line_height, "Компактная": 32, "Свободная": 52}
            header.setDefaultSectionSize(pixels(size[self.options["density"]], self.scale))

    def closeEvent(self, event):
        if self.settings is not None and self.options["geometry"]:
            self.settings.setValue("window", self.saveGeometry())
            self.settings.sync()
        super().closeEvent(event)

    def restyle(self):
        self.colors = c = palette(self.dark, self.accents)
        app = QApplication.instance()
        p = app.style().standardPalette()
        for key, value in (
            (QPalette.Window, "bg"),
            (QPalette.Base, "panel"),
            (QPalette.WindowText, "fg"),
            (QPalette.Text, "fg"),
            (QPalette.Button, "field"),
            (QPalette.ButtonText, "fg"),
            (QPalette.Highlight, "accent"),
            (QPalette.HighlightedText, "ink"),
            (QPalette.PlaceholderText, "muted"),
        ):
            p.setColor(key, QColor(c[value]))
        app.setPalette(p)
        previous_scale = self.scale
        self.scale = scale = factor(self.options["zoom"])
        self.zoom_choice.setCurrentText(self.options["zoom"])
        app.setStyleSheet(style(stylesheet(c), scale))
        layout_scale(self.canvas, scale)
        for grid in self.canvas.findChildren(Grid):
            grid.rescale(scale)
        self.canvas.setMinimumSize(pixels(930, scale), pixels(636, scale))
        if (
            scale != previous_scale
            and self.isVisible()
            and not self.isMaximized()
            and not self.isFullScreen()
        ):
            room = available(self)
            desired = (
                self.canvas.minimumSize().expandedTo(self.canvas.minimumSizeHint()).boundedTo(room)
            )
            if self.size() != getattr(self, "zoom_size", None):
                self.manual_size = self.size()
            target = self.manual_size.expandedTo(desired)
            if scale < previous_scale:
                target = target.boundedTo(self.size())
            self.zoom_size = target
            if target != self.size():
                self.resize(target)
                screen = self.screen().availableGeometry()
                frame = self.frameGeometry()
                self.move(
                    max(screen.left(), min(frame.x(), screen.right() - frame.width() + 1)),
                    max(screen.top(), min(frame.y(), screen.bottom() - frame.height() + 1)),
                )
        self.gear.setToolTip(f"Настройки и справка (Ctrl+,)  ·  {self.options['zoom']}")
        self.theme.setProperty("symbol", "sun" if self.dark else "moon")
        self.theme.setToolTip("Светлая тема" if self.dark else "Тёмная тема")
        self.theme.setAccessibleName(self.theme.toolTip())
        for b in self.findChildren(QPushButton):
            symbol = b.property("symbol")
            if symbol:
                key = {"primary": "ink", "subtle": "accent", "drop": "accent"}.get(
                    b.objectName(), "fg"
                )
                b.setIcon(icon(symbol, c[key], pixels(18, scale)))
                b.setIconSize(QSize(pixels(18, scale), pixels(18, scale)))
        for w in self.findChildren(QLabel):
            if w.property("symbol"):
                side = pixels(30, scale)
                w.setPixmap(icon(w.property("symbol"), c["accent"], side).pixmap(side, side))
        self.update()


def open_path(path):
    if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
        raise OSError("Не удалось открыть результат. Проверьте путь к файлу.")


def launch(factory, check):
    testing = "--self-test" in sys.argv

    def error(kind, exc, tb):
        if testing:
            Path("self-test-error.txt").write_text(
                "".join(traceback.format_exception(kind, exc, tb)), encoding="utf-8"
            )
            os._exit(1)
        QMessageBox.critical(None, "Ошибка", str(exc) or kind.__name__)

    sys.excepthook = error
    app = QApplication([sys.argv[0]])
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI" if os.name == "nt" else "Inter", 10))
    if testing:
        check(app)
    else:
        window = factory()
        if not window.isMaximized():
            window.resize(window.size().boundedTo(available(window)))
        window.show()
        sys.exit(app.exec())
