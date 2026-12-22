"""Exercise desktop settings without touching the real profile or user files."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QTimer, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from desktop import Window
from preferences import Preferences, defaults


def check(app, folder):
    def settings(*args):
        return QSettings(str(folder / "profile.ini"), QSettings.IniFormat)

    def open_window():
        win = Window() if Window.has_files else Window(folder=folder / "data")
        win.show()
        app.processEvents()
        return win

    with patch("ui.QSettings", settings):
        legacy = settings()
        legacy.setValue("dark", True)
        legacy.setValue("options/zoom", "bad")
        legacy.sync()
        win = open_window()
        assert win.dark
        assert win.options["zoom"] == "100%"
        initial_width = win.gear.width()
        initial_font = win.gear.font().pixelSize()
        if win.has_table:
            initial_row = win.table.verticalHeader().defaultSectionSize()

        def key(code):
            QTest.keyClick(win, code, Qt.ControlModifier)
            app.processEvents()

        key(Qt.Key_Plus)
        assert win.options["zoom"] == "110%" and win.gear.width() > initial_width
        key(Qt.Key_Minus)
        assert win.gear.width() == initial_width
        event = QWheelEvent(
            QPointF(10, 10),
            QPointF(10, 10),
            QPoint(),
            QPoint(0, 120),
            Qt.NoButton,
            Qt.ControlModifier,
            Qt.NoScrollPhase,
            False,
        )
        app.sendEvent(win.canvas, event)
        assert win.options["zoom"] == "110%"
        win.zoom_choice.textActivated.emit("200%")
        app.processEvents()
        assert (
            win.gear.font().pixelSize() == initial_font * 2
            and win.gear.width() == initial_width * 2
        )
        if win.has_table:
            assert win.table.verticalHeader().defaultSectionSize() == initial_row * 2
        win.resize(680, 450)
        app.processEvents()
        assert (
            win.view.horizontalScrollBar().maximum() > 0
            and win.view.verticalScrollBar().maximum() > 0
        )
        key(Qt.Key_Plus)
        assert win.options["zoom"] == "200%"
        key(Qt.Key_0)
        assert win.options["zoom"] == "100%" and win.gear.width() == initial_width
        win.zoom_choice.textActivated.emit("75%")
        key(Qt.Key_Minus)
        assert win.gear.width() < initial_width and win.options["zoom"] == "75%"
        key(Qt.Key_0)
        win.resize(1060, 700)
        tabs = []

        def dismiss():
            modal = app.activeModalWidget()
            if isinstance(modal, Preferences):
                tabs.append(modal.stack.currentIndex())
                modal.reject()

        QTimer.singleShot(0, dismiss)
        win.gear.click()
        QTimer.singleShot(0, dismiss)
        win.show_options(2)
        assert tabs == [0, 2]

        edit = Preferences(win)
        edit.reset()
        edit.reject()
        assert win.dark and settings().value("options/theme") == "Тёмная"
        edit = Preferences(win)
        edit.controls["theme"].setCurrentText("Светлая")
        edit.controls["zoom"].setCurrentText("125%")
        if win.has_files:
            edit.controls["remember"].setChecked(True)
            edit.controls["automatic"].setChecked(False)
        if win.has_table:
            edit.controls["density"].setCurrentText("Компактная")
        key, _, value = win.preset_items[0]
        field = edit.controls[key]
        if isinstance(value, bool):
            field.click()
        else:
            field.setText("")
            edit.submit()
            assert edit.result() != QDialog.Accepted and win.dark
            field.setText("Тест.xlsx" if key == "report" else "1200")
        expected = edit.collect()
        edit.submit()
        assert edit.result() == QDialog.Accepted, edit.message.text()
        assert not win.dark and not settings().contains("dark")
        if win.has_files:
            win.keep_folder("source", folder)
        win.resize(1000, 700)
        win.close()
        app.processEvents()
        assert settings().contains("window")
        win = open_window()
        assert win.options == expected and win.gear.width() == 45
        assert win.zoom_choice.currentText() == "125%"
        if win.has_files:
            assert win.last_folder("source") == str(folder)
            if key in win.inputs:
                assert win.inputs[key].text() == expected[key]
        edit = Preferences(win)
        edit.reset()
        edit.reject()
        assert win.options == expected
        edit = Preferences(win)
        edit.reset()
        edit.submit()
        assert win.options == defaults(win)
        assert not settings().contains("folders/source")
        assert not settings().contains("window")
        win.close()


if __name__ == "__main__":
    app = QApplication([])
    app.setStyle("Fusion")
    with TemporaryDirectory() as tmp:
        check(app, Path(tmp))
