from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path
from typing import Dict, List


TABLE_LOAD_ORDER: List[str] = [
    "customers",
    "addresses",
    "suppliers",
    "product_categories",
    "products",
    "product_category_map",
    "inventory",
    "coupons",
    "orders",
    "order_items",
    "order_coupons",
    "payments",
    "refunds",
    "shipments",
    "shipment_tracking",
    "cart_events",
    "page_views",
    "product_reviews",
    "support_tickets",
    "support_messages",
]


def main() -> None:
    root_dir = Path(__file__).resolve().parents[1]
    db_path = root_dir / "ecom.db"
    schema_path = root_dir / "sql" / "schema.sql"
    data_dir = root_dir / "data_raw"

    if not schema_path.exists():
        print(f"Schema file not found: {schema_path}", file=sys.stderr)
        raise SystemExit(1)
    if not data_dir.exists():
        print(f"Data directory not found: {data_dir}", file=sys.stderr)
        raise SystemExit(1)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        drop_existing_tables(conn)
        apply_schema(conn, schema_path)
        summary = load_all_tables(conn, data_dir)
    finally:
        conn.close()

    print("\nLoad summary:")
    print(f"{'Table':25s} {'Rows':>10s} {'Skipped':>10s}")
    print("-" * 50)
    for table in TABLE_LOAD_ORDER:
        stats = summary.get(table, {"loaded": 0, "skipped": 0})
        print(f"{table:25s} {stats['loaded']:10d} {stats['skipped']:10d}")


def drop_existing_tables(conn: sqlite3.Connection) -> None:
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
    )
    tables = [row[0] for row in cursor.fetchall()]
    if not tables:
        return
    print("Dropping existing tables...")
    for table in tables:
        conn.execute(f"DROP TABLE IF EXISTS {table};")
    conn.commit()


def apply_schema(conn: sqlite3.Connection, schema_path: Path) -> None:
    print(f"Applying schema from {schema_path} ...")
    with schema_path.open("r", encoding="utf-8") as fp:
        schema_sql = fp.read()
    conn.executescript(schema_sql)
    conn.commit()


def load_all_tables(conn: sqlite3.Connection, data_dir: Path) -> Dict[str, Dict[str, int]]:
    summary: Dict[str, Dict[str, int]] = {}
    try:
        conn.execute("BEGIN")
        for table in TABLE_LOAD_ORDER:
            csv_path = data_dir / f"{table}.csv"
            if not csv_path.exists():
                print(f"Warning: {csv_path} missing, skipping.")
                summary[table] = {"loaded": 0, "skipped": 0}
                continue
            loaded, skipped = load_table(conn, table, csv_path)
            summary[table] = {"loaded": loaded, "skipped": skipped}
            print(f"Loaded {csv_path.name} ({loaded} rows, {skipped} skipped)")
        conn.commit()
    except Exception as exc:
        conn.rollback()
        print(f"Error during load, transaction rolled back: {exc}", file=sys.stderr)
        raise
    finally:
        conn.execute("VACUUM")
    return summary


def load_table(conn: sqlite3.Connection, table: str, csv_path: Path) -> tuple[int, int]:
    loaded = 0
    skipped = 0
    with csv_path.open("r", newline="", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        if not reader.fieldnames:
            return loaded, skipped
        columns = reader.fieldnames
        placeholders = ", ".join("?" for _ in columns)
        column_list = ", ".join(columns)
        sql = f"INSERT INTO {table} ({column_list}) VALUES ({placeholders})"
        cursor = conn.cursor()
        for row_num, row in enumerate(reader, start=2):
            values = [normalize_value(row[col]) for col in columns]
            try:
                cursor.execute(sql, values)
                loaded += 1
            except sqlite3.Error as exc:
                skipped += 1
                print(
                    f"  Skipped {table} row {row_num}: {exc} | data={row}",
                    file=sys.stderr,
                )
        cursor.close()
    return loaded, skipped


def normalize_value(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if value == "":
        return None
    return value


if __name__ == "__main__":
    main()

