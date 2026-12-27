import re
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook

from app import run
from reconcile import money, parse_table, reconcile

DEMO = Path(__file__).parent / "demo"


def compare(left, right):
    header = ("SKU", "Цена")
    return reconcile(parse_table("Каталог", [header, *left]),
                     parse_table("Поставщик", [header, *right]))


class Rules(unittest.TestCase):
    def test_prices(self):
        for price in ("1 250,45", "1\u00a0250.45", 1250.45, "1250.45"):
            self.assertEqual(money(price), Decimal("1250.45"))
        for price in ("1 2", "3,000", "-1", "1e3", "NaN", None, True, 10**12):
            self.assertIsNone(money(price))

    def test_duplicate_in_catalog(self):
        result = compare([("A", 2), (" A ", 3)], [("A", 5)])
        self.assertEqual(len(result.issues), 3)
        self.assertEqual(result.changes, [])
        self.assertEqual(result.catalog, [("A", 2), (" A ", 3)])

    def test_duplicate_in_supplier(self):
        result = compare([("A", 1)], [("A", 3), ("A", 3)])
        self.assertEqual(len(result.issues), 3)
        self.assertEqual(result.catalog[0][1], 1)

    def test_invalid_price_quarantines_both(self):
        result = compare([("A", "по запросу")], [("A", 7)])
        self.assertEqual(len(result.issues), 2)
        self.assertFalse(result.changes)

    def test_missing_sku_never_matches(self):
        result = compare([("", 1)], [(None, 2)])
        self.assertEqual(len(result.issues), 2)
        self.assertFalse(result.changes)

    def test_exact_keys(self):
        result = compare([("001", 2), ("A", 5)], [("1", 3), ("a", 7)])
        self.assertEqual([c.status for c in result.changes],
                         ["Нет в прайсе"] * 2 + ["Новый"] * 2)

    def test_headers_and_bad_records(self):
        for records in ([], [("SKU", "price")], [("SKU", "price"), ("X",)],
                        [("SKU", "sku", "price"), ("x", "y", "z")],
                        [("sku", "артикул", "цена"), ("a", "b", 5)],
                        [("Артикул", "Сумма"), ("X", 1)]):
            with self.assertRaises(ValueError):
                parse_table("test", records)

    def test_decimal_delta(self):
        result = compare([("003", "0.1")], [("003", "0.3")])
        self.assertEqual(result.changes[0].delta, Decimal("0.2"))


class Integration(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "out.xlsx"
        self.a = self.root / "a.csv"
        self.b = self.root / "b.csv"
        self.a.write_text("sku,price,info\nX,0,=2+2\n", encoding="utf-8-sig")
        self.b.write_text("Цена\tАртикул\n20\tX\n", encoding="utf-8")

    def with_dimension(self, source, ref):
        """Change only the range hint, leaving the actual sheet data intact."""
        path = self.root / "stale.xlsx"
        with ZipFile(source) as src, ZipFile(path, "w") as dest:
            for entry in src.infolist():
                data = src.read(entry)
                if entry.filename == "xl/worksheets/sheet1.xml":
                    data, count = re.subn(br'<dimension ref="[^"]+"',
                                          f'<dimension ref="{ref}"'.encode(), data)
                    self.assertEqual(count, 1)
                dest.writestr(entry, data)
        return path

    def test_stale_xlsx_dimension_keeps_the_whole_catalog(self):
        for i, ref in enumerate(("A1", "A1:E3", "A1:XFD1048576")):
            with self.subTest(ref=ref):
                path = self.with_dimension(DEMO / "catalog.xlsx", ref)
                result = run(path, DEMO / "supplier.csv", self.root / f"report-{i}.xlsx")
                self.assertEqual([row[0] for row in result.catalog],
                                 ["0017", "AU-02", "SD-64", "TR-01", "HD-10", "MIC-4"])
                self.assertEqual([c.sku for c in result.changes if c.status == "Новый"],
                                 ["LED-8"])

    def test_xlsx_sparse_rows_keep_column_positions_and_line_numbers(self):
        path = self.root / "sparse.xlsx"
        book = Workbook()
        book.active.append([" SKU ", "Price", "Note", "   "])
        book.active.append(["X", 10])
        book.active["A5"] = "Y"
        book.active["C5"] = "Нет цены"
        book.active["E5"] = " "
        book.save(path)
        result = run(path, self.b, self.out)
        self.assertEqual(result.catalog, [("X", 20, None), ("Y", None, "Нет цены")])
        self.assertEqual([issue.row.number for issue in result.issues], [5])

    def test_xlsx_values_outside_declared_range_are_checked(self):
        cases = (("=2+2", "D5"), ("#REF!", "D5"), (0, "без заголовка"))
        for i, (value, message) in enumerate(cases):
            with self.subTest(value=value):
                source = self.root / "prices.xlsx"
                output = self.root / f"report-{i}.xlsx"
                book = Workbook()
                book.active.append(["SKU", "Price"])
                book.active.append(["X", 10])
                book.active["D5"] = value
                book.save(source)
                path = self.with_dimension(source, "A1:B2")
                with self.assertRaisesRegex(ValueError, message):
                    run(self.a, path, output)
                self.assertFalse(output.exists())

    def test_conflicting_prices_and_similar_skus_in_export(self):
        self.a.write_text("sku;price\n0017;2500\n17;650\n", encoding="utf-8-sig")
        self.b.write_text(
            'Артикул;Цена;Название, цвет\n'
            '0017;2750,50;"Стойка, белая"\n'
            '17;590;Кабель\n17;690;Кабель\n',
            encoding="utf-8",
        )
        run(self.a, self.b, self.out)
        book = load_workbook(self.out)
        self.addCleanup(book.close)
        self.assertEqual(list(book["Каталог"].values)[1:], [("0017", 2750.5), ("17", 650)])
        self.assertEqual(book["Сводка"]["B5"].value, 1)
        self.assertEqual(book["На проверку"].max_row, 4)

    def test_real_demo(self):
        a, b = DEMO / "catalog.xlsx", DEMO / "supplier.csv"
        original = a.read_bytes(), b.read_bytes()
        run(a, b, self.out)
        self.assertEqual((a.read_bytes(), b.read_bytes()), original)
        wb = load_workbook(self.out)
        self.assertEqual(wb.sheetnames, ["Сводка", "Каталог", "Сверка", "На проверку"])
        self.assertEqual(wb["Сводка"]["B5"].value, 2)
        self.assertEqual(wb["На проверку"].max_row, 7)
        self.assertEqual(wb["Каталог"]["A2"].value, "0017")
        self.assertEqual(wb["Каталог"]["C6"].value, 650)
        self.assertEqual(wb["Каталог"]["D2"].value, 4)
        self.assertAlmostEqual(wb["Сверка"]["F2"].value, 0.1)
        self.assertEqual(wb["Сверка"]["H6"].value, 9)

    def test_zero_and_literal_text(self):
        run(self.a, self.b, self.out)
        wb = load_workbook(self.out)
        self.assertIsNone(wb["Сверка"]["F2"].value)
        self.assertEqual(wb["Каталог"]["B2"].value, 20)
        self.assertEqual(wb["Каталог"]["C2"].data_type, "s")
        self.assertEqual(wb["Каталог"]["C2"].value, "=2+2")

    def test_unchanged_csv_price_is_numeric(self):
        self.b.write_text("price;sku\n0,00;X\n", encoding="utf-8")
        run(self.a, self.b, self.out)
        cell = load_workbook(self.out)["Каталог"]["B2"]
        self.assertEqual((cell.value, cell.data_type), (0, "n"))

    def test_comma_inside_header(self):
        for sep in (";", "\t"):
            with self.subTest(separator=sep):
                self.b.write_text(f"SKU{sep}Price{sep}Name, description\n"
                                  f"X{sep}12,50{sep}Cable, 3m\n", encoding="utf-8")
                result = run(self.a, self.b, self.out)
                self.assertEqual(result.catalog[0][1], Decimal("12.50"))
                self.out.unlink()

    def test_no_overwrite(self):
        self.out.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            run(self.a, self.b, self.out)
        self.assertEqual(self.out.read_bytes(), b"old")

    def test_formulas_rejected(self):
        path = self.root / "prices.xlsx"
        book = Workbook()
        book.active.append(["SKU", "Price"])
        book.active.append(["X", "=2+2"])
        book.save(path)
        with self.assertRaisesRegex(ValueError, "B2"):
            run(self.a, path, self.out)
        self.assertFalse(self.out.exists())

    def test_reject_multiple_sheets(self):
        path = self.root / "prices.xlsx"
        book = Workbook()
        book.create_sheet()
        book.save(path)
        with self.assertRaises(ValueError):
            run(path, self.b, self.out)

    def test_invalid_output(self):
        with self.assertRaises(ValueError):
            run(self.a, self.b, self.a)

    def test_reject_same_input(self):
        with self.assertRaises(ValueError):
            run(self.a, self.a, self.out)

    def test_both_xlsx(self):
        path = self.root / "prices.xlsx"
        book = Workbook()
        book.active.append(["Цена", "Артикул"])
        book.active.append([99, "0017"])
        book.save(path)
        run(DEMO / "catalog.xlsx", path, self.out)
        self.assertEqual(load_workbook(self.out)["Каталог"]["C2"].value, 99)
