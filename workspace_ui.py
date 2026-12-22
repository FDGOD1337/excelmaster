"""File inputs, background jobs and previews for the desktop window."""

import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
)
from scaling import dimensions, pixels
from ui import Base, box, button, label, open_path


class Drop(QPushButton):
    chosen = Signal()

    def __init__(self, title, kind, hint, symbol):
        super().__init__()
        self.kind, self.hint, self.path = kind, hint, None
        self.setText(hint)
        self.setObjectName("drop")
        self.setAccessibleName(title)
        self.setProperty("symbol", symbol)
        dimensions(self, height=46)
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptDrops(True)
        self.clicked.connect(self.pick)

    def flag(self, key, value):
        self.setProperty(key, value)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def pick(self):
        window = self.window()
        start = (
            str(self.path if self.kind == "dir" else self.path.parent)
            if self.path
            else window.last_folder(self.key)
        )
        title = self.accessibleName()
        if self.kind == "dir":
            path = QFileDialog.getExistingDirectory(self, title, start)
        elif self.kind == "save":
            path = QFileDialog.getSaveFileName(
                self,
                title,
                str(Path(start) / window.options["report"]),
                "Excel (*.xlsx)",
                options=QFileDialog.DontConfirmOverwrite,
            )[0]
            if path and not Path(path).suffix:
                path += ".xlsx"
        else:
            path = QFileDialog.getOpenFileName(self, title, start, "Файлы (" + self.kind + ")")[0]
        if path:
            self.use(Path(path))

    def use(self, path):
        self.path = Path(path)
        self.window().keep_folder(self.key, self.path if self.kind == "dir" else self.path.parent)
        self.setToolTip(str(path))
        self.flag("filled", True)
        self.elide()
        self.chosen.emit()

    def elide(self):
        text = self.path.name or str(self.path) if self.path else self.hint
        text = self.fontMetrics().elidedText(
            text,
            Qt.ElideMiddle,
            (
                max(60, self.width() - pixels(57, self.window().scale))
                if hasattr(self.window(), "scale")
                else 90
            ),
        )
        self.setText("  " + text.replace("&", "&&"))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.elide()

    def accepts(self, path):
        if self.kind in ("dir", "save"):
            return path.is_dir()
        return path.is_file() and "*" + path.suffix.lower() in self.kind.split()

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile() and self.accepts(Path(urls[0].toLocalFile())):
            self.flag("over", True)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.flag("over", False)

    def dropEvent(self, event):
        self.flag("over", False)
        path = Path(event.mimeData().urls()[0].toLocalFile())
        if self.accepts(path):
            self.use(path / self.window().options["report"] if self.kind == "save" else path)
            event.acceptProposedAction()


class Workspace(Base):
    has_files = True
    progress_changed = Signal(int)
    confirm = False

    def __init__(self, test=False):
        super().__init__(self.name, self.title, self.accents, test)
        self.loading_example = False
        self.busy = False
        self.preview = self.output = None
        self.inputs = {}
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.poll = QTimer(self, interval=40)
        self.poll.timeout.connect(self.complete)
        self.delay = QTimer(self, singleShot=True, interval=450)
        self.delay.timeout.connect(self.refresh)
        self.demo = button("Проверить на примере", self.choose_demo, "subtle", "play")
        self.bar.insertWidget(self.bar.count() - 3, self.demo)
        area, columns = box(True, gap=16)
        self.body.addWidget(area, 1)
        self.left, form = box(kind="card", margin=20, gap=8)
        dimensions(self.left, width=318)
        self.setMinimumSize(420, 300)
        columns.addWidget(self.left)
        form.addWidget(label(self.form_title, "heading"))
        help_text = label(self.help_text, "muted")
        help_text.setWordWrap(True)
        form.addWidget(help_text)
        for field in self.fields:
            key, title, kind, default, symbol = field
            form.addSpacing(6)
            form.addWidget(label(title, "field"))
            if kind == "text":
                control = QLineEdit(self.options[key])
                control.textChanged.connect(self.changed)
            else:
                control = Drop(title, kind, default, symbol)
                control.key = key
                control.chosen.connect(self.changed)
            self.inputs[key] = control
            form.addWidget(control)
        form.addStretch()
        self.refresh_button = button("Обновить просмотр", self.refresh, symbol="reload")
        form.addWidget(self.refresh_button)
        self.run_button = button(self.action, self.start, "primary", self.action_icon)
        dimensions(self.run_button, min_height=44)
        form.addWidget(self.run_button)

        right, panel = box(kind="card", margin=20, gap=16)
        columns.addWidget(right, 1)
        top, row = box(True)
        row.addWidget(label(self.preview_title, "heading"))
        row.addStretch()
        self.badge = label("Предпросмотр", "tag")
        row.addWidget(self.badge)
        panel.addWidget(top)
        self.stack = QStackedWidget()
        panel.addWidget(self.stack, 1)
        empty, center = box(gap=10)
        center.addStretch()
        tile = label("", "tile")
        dimensions(tile, width=68, height=68)
        tile.setProperty("symbol", self.preview_icon)
        tile.setAlignment(Qt.AlignCenter)
        center.addWidget(tile, 0, Qt.AlignCenter)
        center.addWidget(label(self.empty_title, "heading"), 0, Qt.AlignCenter)
        hint = label(self.empty_text, "muted")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        dimensions(hint, width=350, min_height=66)
        center.addWidget(hint, 0, Qt.AlignCenter)
        center.addStretch()
        self.stack.addWidget(empty)
        detail, layout = box(gap=14)
        self.stack.addWidget(detail)
        self.build_preview(layout)
        bottom, status = box(True, gap=12)
        self.status = label("", "muted")
        self.status.setWordWrap(True)
        dimensions(self.status, min_height=36)
        status.addWidget(self.status, 1)
        self.progress = QProgressBar()
        dimensions(self.progress, width=145, height=6)
        self.progress.setTextVisible(False)
        self.progress_changed.connect(self.update_progress)
        status.addWidget(self.progress)
        self.progress.hide()
        self.open_button = button(
            "Открыть результат", lambda: open_path(self.output), symbol="open"
        )
        status.addWidget(self.open_button)
        self.body.addWidget(bottom)
        self.restyle()
        self.changed()
        self.resize(1060, 666)
        from preferences import install

        install(self)

    def after_zoom(self):
        for field in self.inputs.values():
            if isinstance(field, Drop):
                field.elide()

    def extra_shortcuts(self):
        return [
            ("Ctrl+O", "Выбрать исходные данные", lambda: next(iter(self.inputs.values())).click()),
            (
                "Ctrl+Shift+O",
                "Открыть результат",
                lambda: self.open_button.click() if self.output else None,
            ),
        ]

    def apply_options(self, previous):
        super().apply_options(previous)
        if not self.options["automatic"]:
            self.delay.stop()
        elif not previous["automatic"] and not self.busy and self.ready() and self.preview is None:
            self.delay.start()
        if not self.busy and not self.output:
            for key, field in self.inputs.items():
                if (
                    isinstance(field, QLineEdit)
                    and field.text() == previous[key]
                    and self.options[key] != previous[key]
                ):
                    field.setText(self.options[key])

    def keep_folder(self, key, path):
        if not self.loading_example and self.settings is not None and self.options["remember"]:
            self.settings.setValue("folders/" + key, str(path))

    def last_folder(self, key):
        if self.settings is not None and self.options["remember"]:
            return self.settings.value("folders/" + key, "", type=str)
        return ""

    def metrics(self, layout, titles):
        line, row = box(True)
        self.stats = []
        for i, title in enumerate(titles):
            cell, v = box(kind="tint" if not i else "sub", margin=13, gap=4)
            v.addWidget(label(title, "small"))
            value = label("0", "metric")
            self.stats.append(value)
            v.addWidget(value)
            row.addWidget(cell, 1)
        layout.addWidget(line)

    def set_stats(self, *values):
        for field, value in zip(self.stats, values):
            field.setText(str(value))

    def values(self):
        return {
            k: v.path if isinstance(v, Drop) else v.text().strip() for k, v in self.inputs.items()
        }

    def notify(self, text, error=False):
        text = str(text)
        self.status.setText(text if len(text) <= 118 else text[:115] + "…")
        self.status.setToolTip(text)
        self.status.setStyleSheet("color:" + self.colors["tones"]["bad"][1] if error else "")

    def changed(self):
        self.delay.stop()
        self.preview = self.output = None
        self.stack.setCurrentIndex(0)
        self.open_button.hide()
        self.badge.setText("Предпросмотр")
        self.run_button.setEnabled(False)
        self.notify("Файлы обрабатываются на этом компьютере.")
        if self.ready():
            if self.options["automatic"]:
                self.delay.start()
            else:
                self.notify("Нажмите F5 для предпросмотра.")

    def ready(self):
        return all(v is not None for k, v in self.values().items() if k != "out")

    def choose_demo(self):
        folder = QFileDialog.getExistingDirectory(self, "Где создать папку с примером?")
        if folder:
            self.load_demo(Path(folder))

    def load_demo(self, folder):
        path = Path(tempfile.mkdtemp(prefix=self.name + "-", dir=folder))
        self.loading_example = True
        try:
            for key, value in self.samples(path).items():
                field = self.inputs[key]
                if isinstance(field, Drop):
                    field.use(value)
                else:
                    field.setText(str(value))
        finally:
            self.loading_example = False
        self.refresh()

    def refresh(self):
        self.delay.stop()
        if self.busy:
            return
        if not self.ready():
            self.notify("Выберите исходные файлы или папку для предпросмотра.", True)
            return
        self.submit(False)

    def start(self):
        if self.busy or self.preview is None:
            return
        if "out" in self.inputs and not self.inputs["out"].path:
            self.inputs["out"].pick()
            return
        if (
            self.confirm
            and QMessageBox.question(
                self,
                "Проверка плана",
                f"Переименовать файлов: {len(self.preview)}?\n"
                f"{self.values()['folder']}\n\nПроверьте имена в таблице. Операцию нельзя отменить из окна программы.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        self.submit(True)

    def submit(self, write):
        self.delay.stop()
        self.busy, self.writing = True, write
        self.output = None
        self.open_button.hide()
        self.left.setEnabled(False)
        self.demo.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.notify("Обработка файлов…" if write else "Подготовка предпросмотра…")
        self.future = self.pool.submit(
            self.execute, self.values(), self.preview, write, self.progress_changed.emit
        )
        self.poll.start()

    def update_progress(self, percent):
        if self.busy:
            self.progress.setRange(0, 100)
            self.progress.setValue(percent)

    def complete(self):
        if not self.future.done():
            return
        self.poll.stop()
        self.busy = False
        self.progress.hide()
        self.left.setEnabled(True)
        self.demo.setEnabled(True)
        try:
            self.preview, self.output, text = self.future.result()
            self.render()
        except Exception as exc:
            self.changed()
            self.delay.stop()
            self.notify(str(exc) or type(exc).__name__, True)
            return
        self.stack.setCurrentIndex(1)
        self.badge.setText("Готово" if self.output else "Предпросмотр")
        self.run_button.setEnabled(not self.output and bool(self.preview))
        self.open_button.setVisible(bool(self.output))
        self.notify(text)
        if self.writing and self.output:
            if self.options["sound"]:
                from PySide6.QtWidgets import QApplication

                QApplication.beep()
            if self.options["reveal"]:
                try:
                    open_path(self.output if self.output.is_dir() else self.output.parent)
                except OSError as exc:
                    self.notify("Результат сохранён. " + str(exc), True)

    def closeEvent(self, event):
        if self.busy:
            self.notify("Дождитесь окончания обработки, затем закройте окно.")
            event.ignore()
        else:
            self.delay.stop()
            self.pool.shutdown(wait=False)
            super().closeEvent(event)


def wait_for_job(app, window):
    end = time.monotonic() + 65
    while window.busy or window.delay.isActive():
        app.processEvents()
        if time.monotonic() > end:
            raise TimeoutError(window.status.text())
        time.sleep(0.01)
    app.processEvents()


def exercise(app, cls, verify):
    with tempfile.TemporaryDirectory(prefix="Тест-") as temp:
        win = cls(test=True)
        win.show()
        win.zoom_choice.textActivated.emit("125%")
        app.processEvents()
        assert win.gear.width() == 45 and win.options["zoom"] == "125%"
        win.zoom.change(0)
        assert win.gear.width() == 36 and win.options["zoom"] == "100%"
        from preferences import Preferences

        panel = Preferences(win, 2)
        panel.show()
        app.processEvents()
        assert panel.stack.currentIndex() == 2 and not panel.grab().isNull()
        panel.reject()
        win.load_demo(Path(temp))
        wait_for_job(app, win)
        assert win.preview and not win.output, win.status.text()
        win.theme.click()
        app.processEvents()
        assert win.dark and not win.grab().isNull()
        win.theme.click()
        win.submit(True)
        wait_for_job(app, win)
        assert win.output and win.output.exists(), win.status.text()
        verify(win)
        win.close()
