"""Local desktop preferences, help and keyboard shortcuts."""

from PySide6.QtCore import Qt, QByteArray, QSize
from PySide6.QtGui import QKeySequence, QShortcut, QPainter, QPen, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QLineEdit,
    QStackedWidget,
    QVBoxLayout,
    QPlainTextEdit,
)
from scaling import Form, LEVELS, Zoom, dimensions, pixels, available
from ui import ROOT, box, button, icon, label

VERSION = (ROOT / "VERSION").read_text(encoding="ascii").strip()
THEMES = ("Как в системе", "Светлая", "Тёмная")
DENSITY = ("Обычная", "Компактная", "Свободная")


def use_dark(mode):
    if mode == "Как в системе":
        return QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return mode == "Тёмная"


def defaults(window):
    opts = {"theme": THEMES[0], "geometry": True, "zoom": "100%"}
    if window.has_table:
        opts["density"] = DENSITY[0]
    if window.has_files:
        opts.update(automatic=True, remember=False, reveal=False, sound=False)
    opts.update({key: value for key, _, value in window.preset_items})
    return opts


def read_options(window):
    options = defaults(window)
    store = window.settings
    if store is None:
        options["theme"] = "Светлая"
        return options
    if store.contains("dark") and not store.contains("options/theme"):
        options["theme"] = "Тёмная" if store.value("dark", False, type=bool) else "Светлая"
    for key, value in options.items():
        name = "options/" + key
        if store.contains(name):
            options[key] = store.value(name, value, type=type(value))
    if options["zoom"] not in LEVELS:
        options["zoom"] = "100%"
    if options["theme"] not in THEMES:
        options["theme"] = THEMES[0]
    if "density" in options and options["density"] not in DENSITY:
        options["density"] = DENSITY[0]
    try:
        window.validate_presets(options)
    except ValueError:
        for key, _, value in window.preset_items:
            options[key] = value
    return options


def persist(window, options, reset=False):
    store = window.settings
    if store is not None:
        for key, value in options.items():
            store.setValue("options/" + key, value)
        if reset or not options.get("remember"):
            store.remove("folders")
        if reset or not options["geometry"]:
            store.remove("window")
        store.remove("dark")
        store.sync()
        if store.status() != store.Status.NoError:
            raise OSError("Не удалось сохранить настройки пользователя.")
    previous = window.options
    window.options = options
    window.dark = use_dark(options["theme"])
    window.restyle()
    window.apply_options(previous)
    if hasattr(window, "after_zoom") and previous["zoom"] != options["zoom"]:
        window.after_zoom()


def install(window):
    restored = False
    if window.options["geometry"] and window.settings is not None:
        geo = window.settings.value("window", QByteArray(), type=QByteArray)
        if not geo.isEmpty() and window.restoreGeometry(geo):
            restored = True
    if not restored:
        size = window.size()
        window.resize(pixels(size.width(), window.scale), pixels(size.height(), window.scale))
    window.zoom = Zoom(window)
    window.shortcuts = [
        ("Ctrl+,", "Настройки", lambda: window.show_options(0)),
        ("F1", "Справка", lambda: window.show_options(2)),
        ("F5", "Обновить данные", window.refresh),
    ] + window.extra_shortcuts()
    for sequence, hint, fn in window.shortcuts:
        shortcut = QShortcut(QKeySequence(sequence), window)
        shortcut.activated.connect(fn)
    window.apply_options(window.options)
    QApplication.styleHints().colorSchemeChanged.connect(window.system_theme_changed)


class Choice(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(self.palette().color(QPalette.Text), 1.5))
            scale = getattr(self.window(), "scale", 1)
            x, y = self.width() - pixels(16, scale), self.height() // 2
            painter.drawLine(x - 4, y - 2, x, y + 2)
            painter.drawLine(x, y + 2, x + 4, y - 2)


class ZoomChoice(Choice):
    def __init__(self, owner):
        super().__init__(owner)
        self.addItems(LEVELS)
        self.setAccessibleName("Масштаб интерфейса")
        self.setToolTip("Масштаб интерфейса  ·  Ctrl + колесо мыши  ·  Ctrl+0 для 100%")
        dimensions(self, width=92)
        self.textActivated.connect(lambda level: persist(owner, {**owner.options, "zoom": level}))

    def wheelEvent(self, event):
        # Plain scrolling should not change the user's saved zoom.
        event.ignore()


class SwitchButton:
    """Use readable state labels as well as the theme color."""

    def __init__(self, title, colors):
        self.colors = colors
        self.widget = button("", self.paint, "subtle")
        self.widget.setAccessibleName(title)
        self.widget.setCheckable(True)
        dimensions(self.widget, width=100)
        self.widget.toggled.connect(self.paint)

    def paint(self):
        checked = self.widget.isChecked()
        self.widget.setText("Вкл." if checked else "Выкл.")
        self.widget.setObjectName("subtle" if checked else "")
        self.widget.setIcon(
            icon("check", self.colors["accent"]) if checked else icon("minus", self.colors["muted"])
        )
        self.widget.style().unpolish(self.widget)
        self.widget.style().polish(self.widget)


class Preferences(Form):
    def __init__(self, owner, page=0):
        super().__init__(owner)
        self.owner = owner
        self.controls = {}
        self.reset_requested = False
        self.setWindowTitle(owner.product + " · Настройки")
        shell = self.form
        shell.setContentsMargins(18, 18, 18, 18)
        shell.setSpacing(12)
        main, split = box(True, gap=14)
        shell.addWidget(main, 1)
        side, nav = box(kind="card", margin=12, gap=6)
        dimensions(side, width=188)
        split.addWidget(side)
        logo, row = box(True, margin=5, gap=8)
        pic = label()
        pic.logo_size = 28
        row.addWidget(pic)
        row.addWidget(label(owner.product, "field"), 1)
        nav.addWidget(logo)
        nav.addSpacing(8)
        self.stack = QStackedWidget()
        split.addWidget(self.stack, 1)
        self.tabs = []
        pages = []
        for i, (caption, symbol) in enumerate(
            (
                ("Основные", "gear"),
                (owner.preset_title, owner.preset_icon),
                ("Справка", "help"),
                ("О программе", "info"),
            )
        ):
            tab = button("  " + caption, lambda i=i: self.select(i), "tab")
            tab.setCheckable(True)
            tab.design_css = "text-align:left; padding-left:10px;"
            side_px = pixels(16, self.scale)
            tab.setIcon(icon(symbol, owner.colors["muted"], side_px))
            tab.setIconSize(QSize(side_px, side_px))
            self.tabs.append(tab)
            nav.addWidget(tab)
            panel, layout = box(kind="card", margin=20, gap=8)
            layout.addWidget(label(caption, "heading"))
            self.stack.addWidget(panel)
            pages.append(layout)
        nav.addStretch()
        nav.addWidget(label("   Версия " + VERSION, "small"))
        core, specific, help_page, about = pages
        self.choice(core, "theme", "Тема оформления", THEMES)
        self.choice(core, "zoom", "Масштаб интерфейса", LEVELS)
        self.controls["zoom"].setToolTip(
            "В главном окне — Ctrl и колесо мыши. Ctrl+0 возвращает 100%."
        )
        if owner.has_table:
            self.choice(core, "density", "Высота строк в таблице", DENSITY)
        self.switch(core, "geometry", "Запоминать размер и положение окна")
        if owner.has_files:
            self.switch(core, "automatic", "Обновлять предпросмотр автоматически")
            self.switch(core, "remember", "Запоминать последние папки")
            self.switch(core, "reveal", "Открывать папку после завершения")
            self.switch(core, "sound", "Звуковой сигнал после завершения")
            self.note(
                core,
                "Программа запоминает только пути к папкам. При отключении этой опции сохранённые пути удаляются.",
            )
        else:
            self.note(
                core,
                "Параметры окна общие для деморежима и рабочей базы. Переключить базу можно в верхней части основного окна.",
            )
        core.addStretch()

        for key, title, value in owner.preset_items:
            if isinstance(value, bool):
                self.switch(specific, key, title)
            else:
                field = QLineEdit()
                field.setMaxLength(80)
                self.line(specific, key, title, field)
        self.note(specific, owner.preset_hint)
        if hasattr(owner, "backup_dialog"):
            specific.addSpacing(6)
            specific.addWidget(label("Резервная копия", "field"))
            which = "демонстрационная" if owner.desk.demo else "рабочая"
            self.note(
                specific,
                f"Активная база — {which}. Копия содержит данные учеников и сведения об оплате. Храните её в закрытой папке.",
            )
            specific.addWidget(
                button("Сохранить копию базы…", lambda: owner.backup_dialog(self), "subtle")
            )
        specific.addStretch()

        for i, text in enumerate(owner.instructions, 1):
            entry, row = box(True, gap=10)
            badge = label(str(i), "tag")
            badge.setAlignment(Qt.AlignCenter)
            dimensions(badge, width=27, height=27)
            row.addWidget(badge, 0, Qt.AlignTop)
            self.note(row, text)
            help_page.addWidget(entry)
        help_page.addSpacing(3)
        help_page.addWidget(label("Горячие клавиши", "field"))
        zoom_keys = [
            ("Ctrl++  /  Ctrl+−", "Увеличить или уменьшить", None),
            ("Ctrl+0", "Масштаб 100%", None),
        ]
        for sequence, hint, _ in owner.shortcuts + zoom_keys:
            entry, row = box(True)
            row.addWidget(label(hint, "muted"), 1)
            row.addWidget(label(sequence, "tag"))
            help_page.addWidget(entry)
        help_page.addStretch()

        hero, info = box(True, "tint", 16, 14)
        mark = label()
        mark.logo_size = 52
        info.addWidget(mark)
        text, col = box(gap=4)
        col.addWidget(label(owner.product, "brand"))
        col.addWidget(label("Версия " + VERSION, "muted"))
        info.addWidget(text, 1)
        about.addWidget(hero)
        about.addWidget(label(owner.description, "heading"))
        self.note(
            about,
            "Автор — Илья Карпов. Программа работает локально. Для обработки данных не требуется подключение к интернету.",
        )
        about.addWidget(button("Лицензии Qt", self.licenses))
        about.addStretch()
        about.addWidget(label("© 2026 Илья Карпов", "muted"))
        self.message = label("", "muted")
        self.message.setWordWrap(True)
        self.message.hide()
        shell.addWidget(self.message)
        footer, bottom = box(True, gap=10)
        bottom.addWidget(button("Сбросить настройки", self.reset))
        bottom.addStretch()
        bottom.addWidget(button("Отмена", self.reject))
        self.save_button = button("Сохранить", self.submit, "primary")
        self.save_button.setDefault(True)
        bottom.addWidget(self.save_button)
        shell.addWidget(footer)
        self.populate(owner.options)
        self.select(page)
        self.fit_form(760, 590)

    def select(self, index):
        self.stack.setCurrentIndex(index)
        self.view.verticalScrollBar().setValue(0)
        for i, b in enumerate(self.tabs):
            b.setChecked(i == index)

    @staticmethod
    def note(layout, text):
        line = label(text, "muted")
        line.setWordWrap(True)
        layout.addWidget(line)

    def line(self, layout, key, title, widget):
        panel, row = box(True, gap=8)
        dimensions(panel, min_height=36)
        row.addWidget(label(title, "field"), 1)
        widget.setAccessibleName(title)
        if isinstance(widget, (QLineEdit, QComboBox)):
            dimensions(widget, width=170)
        row.addWidget(widget)
        self.controls[key] = widget
        layout.addWidget(panel)

    def choice(self, layout, key, title, items):
        widget = Choice()
        widget.addItems(items)
        self.line(layout, key, title, widget)

    def switch(self, layout, key, title):
        switch = SwitchButton(title, self.owner.colors)
        side = pixels(16, self.scale)
        switch.widget.setIconSize(QSize(side, side))
        switch.widget.controller = switch
        self.line(layout, key, title, switch.widget)

    def populate(self, values):
        for key, widget in self.controls.items():
            if isinstance(widget, QComboBox):
                widget.setCurrentText(values[key])
            elif isinstance(widget, QLineEdit):
                widget.setText(values[key])
            else:
                widget.setChecked(values[key])
                widget.controller.paint()

    def collect(self):
        values = {}
        for key, widget in self.controls.items():
            if isinstance(widget, QComboBox):
                values[key] = widget.currentText()
            elif isinstance(widget, QLineEdit):
                values[key] = widget.text().strip()
            else:
                values[key] = widget.isChecked()
        return values

    def reset(self):
        self.populate(defaults(self.owner))
        self.reset_requested = True
        self.message.setText(
            "Значения по умолчанию восстановятся после сохранения. Файлы и записи останутся на месте."
        )
        self.message.show()

    def submit(self):
        values = self.collect()
        try:
            self.owner.validate_presets(values)
            persist(self.owner, values, self.reset_requested)
        except (ValueError, OSError) as exc:
            self.select(1)
            self.message.setText(str(exc))
            self.message.show()
            self.view.ensureWidgetVisible(self.message)
            return
        self.accept()

    def licenses(self):
        reader = QDialog(self)
        reader.setWindowTitle("Лицензии Qt")
        reader.resize(
            QSize(pixels(650, self.scale), pixels(480, self.scale)).boundedTo(available(self))
        )
        layout = QVBoxLayout(reader)
        body = QPlainTextEdit((ROOT / "QT-NOTICES.txt").read_text(encoding="utf-8"))
        body.setReadOnly(True)
        layout.addWidget(body)
        layout.addWidget(button("Закрыть", reader.accept))
        reader.exec()
