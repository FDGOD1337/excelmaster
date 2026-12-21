"""Write an auditable Excel workbook with literal input values."""
from collections import Counter
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as letter

NAVY, TEAL, INK = "162F49", "116963", "213F55"
RUB = '#,##0.00;[Red](#,##0.00);0.00'
PERCENT = '+0.00%;-0.00%;0.00%'
LABELS = ("Рост", "Снижение", "Без изменений", "Новый", "Нет в прайсе")


def fill(color):
    return PatternFill("solid", fgColor=color)


def write(cell, value):
    if isinstance(value, str) and len(value) > 32767:
        raise ValueError("Значение превышает лимит Excel в 32 767 символов")
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"  # CSV content such as '=2+2' must remain text.


def sheet(book, name, headers, widths, rows, formats=None, color=TEAL):
    ws = book.create_sheet(name)
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.tabColor = color
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "B2"
    for j, (title, width) in enumerate(zip(headers, widths), 1):
        ws.column_dimensions[letter(j)].width = max(width, len(title) + 6)
        c = ws.cell(1, j)
        write(c, title)
        c.font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        c.fill = fill(color)
        c.alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 29
    band = fill("EFF5F8")
    for i, values in enumerate(rows, 2):
        ws.row_dimensions[i].height = 21
        for j, value in enumerate(values, 1):
            c = ws.cell(i, j)
            write(c, value)
            if i % 2 == 0:
                c.fill = band
            if formats and j in formats:
                c.number_format = formats[j]
    ws.auto_filter.ref = ws.dimensions
    return ws


def summary(book, old_name, new_name, old, new, result):
    ws = book.active
    ws.title = "Сводка"
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = NAVY
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 72
    counts = Counter(c.status for c in result.changes)
    lines = [
        ("ExcelMaster", "Сверка цен поставщика  /  ₽"),
        ("Каталог", old_name),
        ("Поставщик", new_name),
        ("Строк на входе", f"{len(old.rows)} в каталоге  ·  {len(new.rows)} в прайсе"),
        ("Обновлено цен", counts["Рост"] + counts["Снижение"]),
        ("Сверка", "Артикулы без ошибок и дублей"),
        *((key, counts[key]) for key in LABELS),
        ("На проверку", "Строки обоих файлов, исключённые из сверки"),
        ("Всего спорных строк", len(result.issues)),
        ("Как читать отчёт", "Правила обработки"),
        ("Каталог", "Обновлены только однозначные совпадения. Порядок сохранён."),
        ("Сверка", "Разница = новая цена минус старая. Процент от нуля пуст."),
        ("На проверку", "Если цена неверна или есть дубль, проверьте весь артикул."),
        ("Номера строк", "Отсчёт с 1, включая заголовок. Для CSV считаются записи."),
    ]
    for i, values in enumerate(lines, 1):
        title = i in (1, 6, 12, 14)
        ws.row_dimensions[i].height = 36 if i == 1 else 25
        for j, value in enumerate(values, 1):
            c = ws.cell(i, j)
            write(c, value)
            bg = NAVY if i == 1 else TEAL if title else "EEF4F8" if i % 2 == 0 else "FAFCFD"
            c.fill = fill(bg)
            c.font = Font(name="Calibri", size=15 if i == 1 else 11,
                          bold=title or j == 1 or isinstance(value, int),
                          color="FFFFFF" if title else INK)
            c.alignment = Alignment(horizontal="left", vertical="center", indent=1)


def change_rows(result):
    for c in result.changes:
        old, new = c.before, c.after
        pct = c.delta / old.price if old and new and old.price else None
        yield (c.sku, c.status, old and old.price, new and new.price, c.delta, pct,
               old and old.number, new and new.number)


def export(output, old_name, new_name, old, new, result):
    book = Workbook()
    summary(book, old_name, new_name, old, new, result)
    widths = [min(54, max(17, max(len(str(row[j])) for row in result.catalog) + 3))
              for j in range(len(old.headers))]
    sheet(book, "Каталог", old.headers, widths, result.catalog,
          {old.price_index + 1: RUB}, NAVY)
    diff = sheet(book, "Сверка",
                 ["Артикул", "Статус", "Было, ₽", "Стало, ₽", "Разница, ₽",
                  "Доля, %", "Стр. каталога", "Стр. прайса"],
                 [18, 22, 16, 16, 18, 16, 18, 18], change_rows(result),
                 {3: RUB, 4: RUB, 5: RUB, 6: PERCENT})
    colors = {"Рост": "FFE4D5", "Снижение": "D2F3E8", "Новый": "DEEAFB",
              "Нет в прайсе": "FDF1C8"}
    for i, change in enumerate(result.changes, 2):
        if change.status in colors:
            diff.cell(i, 2).fill = fill(colors[change.status])
    sheet(book, "На проверку", ["Источник", "Строка", "Артикул", "Цена", "Причина"],
          [20, 14, 20, 20, 75],
          ((p.source, p.row.number, p.row.sku, p.raw_price, p.reason)
           for p in result.issues), color="96502C")
    # Finish building the workbook before attempting exclusive creation.
    buffer = BytesIO()
    book.save(buffer)
    with output.open("xb") as stream:
        try:
            stream.write(buffer.getbuffer())
            stream.flush()
        except OSError:
            stream.close()
            output.unlink(missing_ok=True)
            raise
