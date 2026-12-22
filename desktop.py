"""Compare both price lists in memory, then write the reviewed workbook."""

from contextlib import closing
from shutil import copyfile

from app import read
from reconcile import parse_table, reconcile
from report import export
from ui import ROOT, Grid, box, button, launch
from workspace_ui import Workspace, exercise


def price(row):
    return (
        "—"
        if not row
        else f"{row.price:,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00")
    )


class Window(Workspace):
    preset_title, preset_icon = "Сверка", "grid"
    preset_items = [
        ("report", "Имя нового отчёта", "Сверка.xlsx"),
        ("review", "Сначала показывать спорные строки", False),
    ]
    preset_hint = "Имя подставляется при выборе нового отчёта. Если спорных строк нет, программа сразу покажет результаты сверки."
    instructions = [
        "Перетащите каталог и прайс в поля слева. В обеих таблицах нужны артикул и цена.",
        "Откройте вкладку «На проверку». Цены для дублей и ошибок останутся прежними.",
        "Выберите новое имя XLSX и сохраните отчёт. Если файл изменился, сначала нажмите F5.",
    ]

    def validate_presets(self, values):
        from pathlib import PureWindowsPath

        name = values["report"]
        if (
            not name.lower().endswith(".xlsx")
            or not name[:-5].strip()
            or any(c in name for c in '<>:"/\\|?*')
            or PureWindowsPath(name).is_reserved()
        ):
            raise ValueError("Укажите допустимое имя файла без пути с расширением .xlsx.")

    name, title = "ExcelMaster", "Сверка прайсов"
    accents = (
        "#08795D",
        "#05634C",
        "#E4F6EF",
        "#FFFFFF",
        "#54DCB1",
        "#85E7C5",
        "#163D36",
        "#09271D",
    )
    fields = [
        ("old", "Каталог магазина", "*.xlsx *.csv", "Выбрать XLSX или CSV", "grid"),
        ("new", "Прайс поставщика", "*.xlsx *.csv", "Выбрать XLSX или CSV", "grid"),
        ("out", "Новый отчёт", "save", "Сохранить как XLSX", "save"),
    ]
    form_title, preview_title = "Файлы", "Изменения цен"
    help_text = "Перетащите файлы в поля ниже или выберите их на компьютере."
    empty_title = "Добавьте две таблицы"
    empty_text = "Для сверки нужны столбцы «Артикул» и «Цена» или SKU и Price. Здесь появятся изменения и спорные строки."
    action, action_icon, preview_icon = "Сохранить отчёт", "save", "grid"

    def build_preview(self, layout):
        self.metrics(layout, ["Изменено цен", "Новых товаров", "Строк на проверку"])
        tabs, row = box(True, gap=6)
        self.tabs = []
        for i, text in enumerate(("Сверка", "На проверку")):
            tab = button(text, lambda i=i: self.display(i), "tab")
            tab.setCheckable(True)
            self.tabs.append(tab)
            row.addWidget(tab)
        row.addStretch()
        layout.addWidget(tabs)
        self.table = Grid()
        layout.addWidget(self.table, 1)

    def render(self):
        result = self.preview[2]
        self.set_stats(
            sum(c.status in ("Рост", "Снижение") for c in result.changes),
            sum(c.status == "Новый" for c in result.changes),
            len(result.issues),
        )
        self.display(1 if not result.changes or (result.issues and self.options["review"]) else 0)

    def display(self, index):
        for i, tab in enumerate(self.tabs):
            tab.setChecked(index == i)
        result = self.preview[2]
        if index == 0:
            colors = {"Рост": "warn", "Снижение": "ok", "Новый": "info", "Нет в прайсе": "bad"}
            rows = [
                (
                    c.sku,
                    price(c.before),
                    price(c.after),
                    (
                        f"{c.delta:+,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00")
                        if c.delta
                        else "—"
                    ),
                    (c.status, colors.get(c.status, "neutral")),
                )
                for c in result.changes
            ]
            self.table.fill(
                ["Артикул", "Было, ₽", "Стало, ₽", "Разница, ₽", "Статус"],
                rows,
                [0, 90, 90, 103, 131],
                (1, 2, 3),
            )
        else:
            rows = [
                (
                    p.row.sku or "—",
                    p.source,
                    p.row.number,
                    str(p.raw_price if p.raw_price is not None else "—"),
                    p.reason,
                )
                for p in result.issues
            ]
            self.table.fill(
                ["Артикул", "Источник", "Строка", "Цена", "Причина"], rows, [95, 108, 72, 90, 0]
            )

    @staticmethod
    def samples(folder):
        for name in ("catalog.xlsx", "supplier.csv"):
            copyfile(ROOT / "demo" / name, folder / name)
        return dict(
            old=folder / "catalog.xlsx", new=folder / "supplier.csv", out=folder / "report.xlsx"
        )

    @staticmethod
    def execute(v, preview, write, progress):
        if write:
            if v["out"].suffix.lower() != ".xlsx" or v["out"].exists():
                raise ValueError("Укажите новое имя отчёта с расширением .xlsx.")
            export(v["out"], v["old"].name, v["new"].name, *preview)
            return preview, v["out"], "Отчёт сохранён. Исходные таблицы не изменены."
        if v["old"].samefile(v["new"]):
            raise ValueError("Выберите два разных файла.")
        with closing(read(v["old"])) as rows:
            old = parse_table("Каталог", rows)
        progress(40)
        with closing(read(v["new"])) as rows:
            new = parse_table("Поставщик", rows)
        progress(80)
        result = reconcile(old, new)
        return (old, new, result), None, "Отчёт будет сохранён по данным предпросмотра."


def verify(win):
    from openpyxl import load_workbook

    book = load_workbook(win.output)
    try:
        assert book["Каталог"]["A2"].value == "0017"
        assert book["Каталог"]["C2"].value == 2750
        assert book["На проверку"].max_row == 7
        win.tabs[1].click()
        assert win.table.model().rowCount() == 6
    finally:
        book.close()


if __name__ == "__main__":
    launch(Window, lambda app: exercise(app, Window, verify))
