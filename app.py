"""Local CLI for updating a flat catalog and auditing supplier prices."""
import argparse
import csv
from contextlib import closing
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException, IllegalCharacterError

from reconcile import PRICE, SKU, clean, parse_table, reconcile
from report import export


def csv_separator(stream):
    """Find the delimiter that separates both required headers."""
    matches = []
    for separator in (";", ",", "\t"):
        stream.seek(0)
        rows = csv.reader(stream, delimiter=separator, strict=True)
        try:
            header = next(rows, [])
        except csv.Error:
            continue
        keys = {field.strip().casefold() for field in header}
        if keys & SKU and keys & PRICE:
            matches.append(separator)
    stream.seek(0)
    if len(matches) != 1:
        raise ValueError("Не удалось определить разделитель CSV. Проверьте заголовки SKU и Price")
    return matches[0]


def xlsx_rows(sheet, filename):
    # Exporters can leave a stale <dimension>. Stream actual rows once,
    # without clipping data or expanding a sparse sheet to its declared size.
    sheet.reset_dimensions()
    width = None
    for number, cells in enumerate(sheet.rows, 1):
        values = []
        for cell in cells:
            if cell.data_type in ("f", "e"):
                raise ValueError(f"{filename} — формула или ошибка в {cell.coordinate}. "
                                 "Вставьте только значения")
            values.append(cell.value)
        if width is None:
            while values and not clean(values[-1]):
                values.pop()
            width = len(values)
        elif len(values) > width:
            if any(map(clean, values[width:])):
                raise ValueError(f"{filename} — данные без заголовка в строке {number}")
            del values[width:]
        elif values and len(values) < width:
            values.extend([None] * (width - len(values)))
        # Empty rows still count towards the source row numbers in the report.
        yield tuple(values)


def read(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            delimiter = csv_separator(stream)
            yield from csv.reader(stream, delimiter=delimiter, strict=True)
    elif path.suffix.lower() == ".xlsx":
        book = load_workbook(path, read_only=True, keep_links=False)
        try:
            if len(book.worksheets) != 1:
                raise ValueError(f"{path.name} — нужен один лист")
            yield from xlsx_rows(book.worksheets[0], path.name)
        finally:
            book.close()
    else:
        raise ValueError(f"{path.name} — поддерживаются только CSV и XLSX")


def run(old, new, output):
    if output.suffix.lower() != ".xlsx":
        raise ValueError("Укажите выходной файл с расширением .xlsx")
    if old.samefile(new):
        raise ValueError("Для сверки нужны два разных файла")
    with closing(read(old)) as records:
        catalog = parse_table("Каталог", records)
    with closing(read(new)) as records:
        supplier = parse_table("Поставщик", records)
    result = reconcile(catalog, supplier)
    export(output, old.name, new.name, catalog, supplier, result)
    return result


def main():
    parser = argparse.ArgumentParser(description="Сверка каталога с ценами поставщика")
    parser.add_argument("catalog", type=Path)
    parser.add_argument("supplier", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = run(args.catalog, args.supplier, args.output)
    except (OSError, ValueError, csv.Error, BadZipFile, InvalidFileException,
            IllegalCharacterError, KeyError) as error:
        parser.error(str(error))
    count = sum(c.status in ("Рост", "Снижение") for c in result.changes)
    try:
        print(f"Обновлено цен — {count}. Строк на проверку — {len(result.issues)}.")
    except UnicodeEncodeError:
        # Some redirected Windows consoles cannot represent Cyrillic.
        print(f"Updated prices: {count}. Rows to review: {len(result.issues)}.")


if __name__ == "__main__":
    main()
