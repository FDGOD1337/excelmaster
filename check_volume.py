"""Repeatable smoke test on two 10,000-record inputs."""
import tempfile
from pathlib import Path

from openpyxl import load_workbook

from app import run


def main():
    with tempfile.TemporaryDirectory() as folder:
        a, b, out = (Path(folder) / f for f in ("old.csv", "new.csv", "out.xlsx"))
        for path, change in [(a, 0), (b, 1)]:
            with path.open("w", encoding="utf-8") as stream:
                stream.write("SKU,Price\n")
                for i in range(10000):
                    stream.write(f"{i:06},{100 + i + change * (i % 2)}\n")
        run(a, b, out)
        wb = load_workbook(out, read_only=True)
        try:
            assert wb["Сводка"]["B5"].value == 5000
            assert wb["Каталог"].max_row == 10001
            for i, row in enumerate(wb["Каталог"].iter_rows(min_row=2, values_only=True)):
                assert row == (f"{i:06}", 100 + i + i % 2)
        finally:
            wb.close()
        print("OK: 10,000 catalog rows verified; 5,000 price updates.")


if __name__ == "__main__":
    main()
