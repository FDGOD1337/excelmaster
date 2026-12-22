"""Interface zoom, applied to logical Qt pixels on top of the monitor DPI."""

import re
from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QBoxLayout,
    QDialog,
    QFrame,
    QScrollArea,
    QStackedLayout,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

LEVELS = ("75%", "80%", "90%", "100%", "110%", "125%", "150%", "175%", "200%")


def factor(value):
    return int(value[:-1]) / 100 if value in LEVELS else 1.0


def pixels(value, scale):
    return max(1, round(value * scale)) if value > 0 else value


def style(text, scale):
    return re.sub(r"(\d+)px", lambda m: f"{pixels(int(m[1]),scale)}px", text)


def dimensions(widget, *, width=None, height=None, min_width=None, min_height=None):
    """Keep the design dimensions to avoid accumulating rounding errors."""
    widget.design_sizes = (width, height, min_width, min_height)
    apply_size(widget, 1)


def apply_size(widget, scale):
    for setter, value in zip(
        (
            widget.setFixedWidth,
            widget.setFixedHeight,
            widget.setMinimumWidth,
            widget.setMinimumHeight,
        ),
        widget.design_sizes,
    ):
        if value is not None:
            setter(pixels(value, scale))


def layout_scale(widget, scale):
    """Walk app layouts only. Leave Qt's internal scroll bars and popups alone."""
    if hasattr(widget, "design_sizes"):
        apply_size(widget, scale)
    if hasattr(widget, "design_css"):
        widget.setStyleSheet(style(widget.design_css, scale))
    if hasattr(widget, "logo_size"):
        side = pixels(widget.logo_size, scale)
        widget.setPixmap(widget.window().windowIcon().pixmap(side, side))
    layout = widget.layout()
    if not isinstance(layout, (QBoxLayout, QStackedLayout)):
        return
    if not hasattr(widget, "design_spacing"):
        widget.design_spacing = (layout.getContentsMargins(), layout.spacing())
    margins, gap = widget.design_spacing
    layout.setContentsMargins(*(pixels(x, scale) for x in margins))
    layout.setSpacing(pixels(gap, scale))
    for i in range(layout.count()):
        child = layout.itemAt(i).widget()
        if child is not None:
            layout_scale(child, scale)
    layout.invalidate()


class CanvasLayout(QVBoxLayout):
    # Tables and previews can shrink below their preferred height. Using
    # heightForWidth here would force an extra scroll bar around such tables.
    def hasHeightForWidth(self):
        return False


def scroll_view(content):
    view = QScrollArea()
    view.setFrameShape(QFrame.NoFrame)
    view.setWidgetResizable(True)
    view.setWidget(content)
    view.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    return view


def available(window):
    screen = window.screen().availableGeometry()
    return QSize(max(240, screen.width() - 32), max(180, screen.height() - 72))


class Form(QDialog):
    """Make all form fields reachable when the scaled form exceeds the desktop."""

    def __init__(self, owner):
        super().__init__(owner)
        self.scale = owner.scale
        self.content = QWidget()
        self.content.setObjectName("canvas")
        self.form = QVBoxLayout(self.content)
        self.view = scroll_view(self.content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.view)

    def fit_form(self, width, height=0):
        layout_scale(self.content, self.scale)
        self.content.ensurePolished()
        self.form.activate()
        width = max(pixels(width, self.scale), self.form.minimumSize().width())
        height = max(
            pixels(height, self.scale),
            self.form.sizeHint().height(),
            self.form.heightForWidth(width),
        )
        self.content.setMinimumWidth(width)
        limit = available(self.parentWidget())
        if height > limit.height():
            width += pixels(16, self.scale)
        self.resize(QSize(width, height).boundedTo(limit))
        self.setMinimumSize(QSize(min(width, 460), min(height, 300)).boundedTo(limit))


class Zoom(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.owner = window
        self.delta = 0
        for key, step in (
            ("Ctrl++", 1),
            ("Ctrl+=", 1),
            ("Ctrl+Shift++", 1),
            ("Ctrl+-", -1),
            ("Ctrl+0", 0),
        ):
            keybind = QShortcut(QKeySequence(key), window)
            keybind.activated.connect(lambda step=step: self.change(step))
        for widget in [window, window.view, *window.view.findChildren(QWidget)]:
            widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if (
            event.type() == QEvent.Wheel
            and event.modifiers() == Qt.ControlModifier
            and obj.window() is self.owner
            and event.angleDelta().y()
        ):
            self.delta += event.angleDelta().y()
            if abs(self.delta) >= 120:
                self.change(1 if self.delta > 0 else -1)
                self.delta = 0
            event.accept()
            return True
        return False

    def change(self, step):
        from preferences import persist

        window = self.owner
        index = LEVELS.index(window.options["zoom"])
        level = LEVELS[max(0, min(len(LEVELS) - 1, index + step))] if step else "100%"
        if level != window.options["zoom"]:
            persist(window, {**window.options, "zoom": level})
        QToolTip.showText(
            window.mapToGlobal(QPoint(16, 16)), f"Масштаб  {level}   ·   Ctrl+0  —  100%", window
        )
