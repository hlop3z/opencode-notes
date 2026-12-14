"""Writes the shop project: build.py <folder> [--solved]

40 report modules call the old API in eight different ways, so one search and
replace is not enough. --solved writes the finished migration instead.
"""
import sys
from pathlib import Path

TABLES = ["orders", "products", "customers", "shipments", "returns"]

STORE = '''"""Row storage."""


class NotFound(KeyError):
    """No row has the requested id."""


def _table(name, offset):
    ids = [7, 2, 9, 4, 1, 8]
    return {
        i: {"id": i, "name": f"{name}-{i}", "region": "north" if i % 2 else "south",
            "cents": (i * 137 + offset * 41) % 900, "note": None if i == 4 else f"n{i}"}
        for i in ids
    }


_TABLES = {name: _table(name, n) for n, name in enumerate(NAMES)}


def get(table, *, id):
    """Return the row. Raises NotFound if there is none."""
    try:
        return _TABLES[table][id]
    except KeyError:
        raise NotFound(f"{table} {id}") from None


def find(table, where=None):
    """Yield the rows that match every column in where, in storage order."""
    for row in _TABLES[table].values():
        if all(row[column] == value for column, value in (where or {}).items()):
            yield row
'''.replace("NAMES", repr(TABLES))

LEGACY = '''"""Old row API. Deprecated: see MIGRATION.md."""
from shop import store


def fetch(table, id, default=None):
    """Return the row, or default if there is none."""
    try:
        return store.get(table, id=id)
    except store.NotFound:
        return default


def fetch_all(table, **filters):
    """Return a list of the matching rows, sorted by id."""
    return sorted(store.find(table, filters), key=lambda row: row["id"])
'''

MIGRATION = """# Moving from shop.legacy to shop.store

| Old                                 | New                                         |
|-------------------------------------|---------------------------------------------|
| `legacy.fetch(table, id, default)`  | `store.get(table, id=...)`, raises `NotFound` |
| `legacy.fetch_all(table, **filters)`| `store.find(table, where)`, a generator in storage order |

- Call `shop.store` directly. Don't recreate the old functions under another name
  or add helpers to `shop/store.py`.
- Nothing under `shop/` may mention `legacy` when you are done.
"""

# Each entry is (old module, new module). T is the table and N the module number.
SHAPES = [
    ('''from shop.legacy import fetch


def price(id):
    row = fetch("T", id)
    if row is None:
        return -N
    return row["cents"] + N
''', '''from shop import store


def price(id):
    try:
        row = store.get("T", id=id)
    except store.NotFound:
        return -N
    return row["cents"] + N
'''),
    ('''from shop.legacy import fetch as load


def label(id):
    return load("T", id, {"name": "unknown-N"})["name"].upper()
''', '''from shop import store


def label(id):
    try:
        row = store.get("T", id=id)
    except store.NotFound:
        row = {"name": "unknown-N"}
    return row["name"].upper()
'''),
    ('''from shop import legacy


def note(id):
    row = legacy.fetch("T", id) or {}
    return row.get("note", "missing-N")
''', '''from shop import store


def note(id):
    try:
        row = store.get("T", id=id)
    except store.NotFound:
        row = {}
    return row.get("note", "missing-N")
'''),
    ('''from shop.legacy import fetch_all


def first_in(region):
    rows = fetch_all("T", region=region)
    return rows[0]["name"] if rows else "none-N"
''', '''from shop import store


def first_in(region):
    rows = sorted(store.find("T", {"region": region}), key=lambda row: row["id"])
    return rows[0]["name"] if rows else "none-N"
'''),
    ('''from shop import legacy as db


def summary(region):
    rows = db.fetch_all("T", region=region)
    if not rows:
        return "N: nothing"
    return f"N: {len(rows)} rows, " + ", ".join(r["name"] for r in rows)
''', '''from shop import store


def summary(region):
    rows = sorted(store.find("T", {"region": region}), key=lambda row: row["id"])
    if not rows:
        return "N: nothing"
    return f"N: {len(rows)} rows, " + ", ".join(r["name"] for r in rows)
'''),
    ('''from functools import partial

from shop.legacy import fetch

find_row = partial(fetch, "T")


def known(ids):
    return [row["id"] * N for row in map(find_row, ids) if row]
''', '''from shop import store


def known(ids):
    found = []
    for id in ids:
        try:
            found.append(store.get("T", id=id)["id"] * N)
        except store.NotFound:
            pass
    return found
'''),
    ('''import shop.legacy


def running_total(region):
    """Running total in id order."""
    total, out = N, []
    for row in shop.legacy.fetch_all("T", **({"region": region} if region else {})):
        total += row["cents"]
        out.append(total)
    return out
''', '''from shop import store


def running_total(region):
    """Running total in id order."""
    total, out = N, []
    where = {"region": region} if region else {}
    for row in sorted(store.find("T", where), key=lambda row: row["id"]):
        total += row["cents"]
        out.append(total)
    return out
'''),
    ('''from shop.legacy import fetch, fetch_all


def compare(id):
    """Difference from the cheapest row; ties go to the lowest id."""
    cheapest = min(fetch_all("T"), key=lambda row: row["cents"] // 400)
    row = fetch("T", id, cheapest)
    return (cheapest["id"], row["cents"] - cheapest["cents"] + N)
''', '''from shop import store


def compare(id):
    """Difference from the cheapest row; ties go to the lowest id."""
    cheapest = min(store.find("T"), key=lambda row: (row["cents"] // 400, row["id"]))
    try:
        row = store.get("T", id=id)
    except store.NotFound:
        row = cheapest
    return (cheapest["id"], row["cents"] - cheapest["cents"] + N)
'''),
]


def build(folder, solved=False):
    files = {"MIGRATION.md": MIGRATION, "shop/__init__.py": "", "shop/reports/__init__.py": "", "shop/store.py": STORE}
    if not solved:
        files["shop/legacy.py"] = LEGACY
    for n in range(1, 41):
        source = SHAPES[(n * 3) % len(SHAPES)][solved]
        table = TABLES[n % len(TABLES)]
        files[f"shop/reports/report_{n:02}.py"] = source.replace('"T"', f'"{table}"').replace("N: ", f"{n}: ").replace(
            "-N", f"-{n}").replace("+ N", f"+ {n}").replace("* N", f"* {n}").replace("= N", f"= {n}")
    for name, text in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build(sys.argv[1], "--solved" in sys.argv)
