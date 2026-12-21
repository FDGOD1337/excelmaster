"""Table validation and price reconciliation. No file I/O."""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
import re

SKU = {"артикул", "sku"}
PRICE = {"цена", "price"}
MONEY = re.compile(r"(?:[0-9]+|[0-9]{1,3}(?: [0-9]{3})+)(?:[.,][0-9]{1,2})?")


@dataclass(frozen=True)
class Row:
    number: int
    values: tuple
    sku: str
    price: Decimal | None


@dataclass
class Table:
    name: str
    headers: tuple
    price_index: int
    rows: list[Row]


@dataclass(frozen=True)
class Change:
    sku: str
    status: str
    before: Row | None
    after: Row | None

    @property
    def delta(self):
        if self.before and self.after:
            return self.after.price - self.before.price
        return None


@dataclass(frozen=True)
class Issue:
    source: str
    row: Row
    raw_price: object
    reason: str


@dataclass
class Result:
    catalog: list[tuple]
    changes: list[Change]
    issues: list[Issue]


def clean(value):
    return "" if value is None else str(value).strip()


def money(value):
    raw = clean(value).replace("\u00a0", " ").replace("\u202f", " ")
    if not MONEY.fullmatch(raw):
        return None
    amount = Decimal(raw.replace(" ", "").replace(",", "."))
    return amount if amount < 10**12 else None


def parse_table(name, records):
    records = iter(records)
    headers = tuple(map(clean, next(records, ())))
    keys = [h.casefold() for h in headers]
    if not keys or "" in keys or len(keys) != len(set(keys)):
        raise ValueError(f"{name} — нужны непустые уникальные заголовки")

    def column(aliases):
        indexes = [i for i, key in enumerate(keys) if key in aliases]
        if len(indexes) != 1:
            raise ValueError(f"{name} — нужен один столбец из {sorted(aliases)}")
        return indexes[0]

    sku_col, price_col = column(SKU), column(PRICE)
    rows = []
    for n, record in enumerate(records, 2):
        if not any(map(clean, record)):
            continue
        if len(record) != len(headers):
            raise ValueError(f"{name} — неверное число полей в строке {n}")
        sku = clean(record[sku_col])
        rows.append(Row(n, tuple(record), sku, money(record[price_col])))
    if not rows:
        raise ValueError(f"{name} — нет строк с данными")
    return Table(name, headers, price_col, rows)


def reconcile(old: Table, new: Table) -> Result:
    # Quarantine the whole SKU on both sides, including a valid counterpart.
    groups = defaultdict(lambda: ([], []))
    issues, changes, updates = [], [], {}
    for side, table in enumerate((old, new)):
        for row in table.rows:
            if row.sku:
                groups[row.sku][side].append(row)
            else:
                issues.append(Issue(table.name, row, row.values[table.price_index],
                                    "Пустой артикул"))

    for sku, (left, right) in groups.items():
        reasons = []
        for table, rows in ((old, left), (new, right)):
            if len(rows) > 1:
                reasons.append(f"Дубль ({table.name})")
            if any(r.price is None for r in rows):
                reasons.append(f"Ошибка цены ({table.name})")
        if reasons:
            for table, rows in ((old, left), (new, right)):
                issues.extend(Issue(table.name, r, r.values[table.price_index],
                                    " · ".join(reasons)) for r in rows)
            continue
        a = left[0] if left else None
        b = right[0] if right else None
        if not a:
            status = "Новый"
        elif not b:
            status = "Нет в прайсе"
        elif a.price == b.price:
            status = "Без изменений"
        else:
            status = "Рост" if b.price > a.price else "Снижение"
            updates[a.number] = b.price
        changes.append(Change(sku, status, a, b))

    catalog = []
    for row in old.rows:
        values = list(row.values)
        # Keep the price column numeric even for unchanged CSV prices.
        if row.price is not None:
            values[old.price_index] = updates.get(row.number, row.price)
        catalog.append(tuple(values))
    return Result(catalog, changes, issues)
