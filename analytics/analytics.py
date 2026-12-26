"""Compare two equivalent analytical queries on PostgreSQL and DuckDB.
Run against the dedicated seeded database. Exports only non-user event/club data.
Install: python -m pip install "psycopg[binary]" duckdb python-dotenv
"""
import csv
import os
from pathlib import Path
from statistics import median
from time import perf_counter

import duckdb
import psycopg
from dotenv import load_dotenv

load_dotenv()
data_dir = Path(__file__).resolve().parent / "snapshots"
data_dir.mkdir(exist_ok=True)

exports = {
    "events": "SELECT event_id, club_id, start_at FROM events",
    "clubs": "SELECT club_id, category_id FROM clubs",
    "categories": "SELECT category_id, name FROM categories",
}

queries = {
    "Monthly event count": """
        SELECT CAST(date_trunc('month', start_at) AS DATE) AS month,
               COUNT(*) AS total_events
        FROM events GROUP BY month ORDER BY month
    """,
    "Events by category": """
        SELECT ca.name AS category, COUNT(e.event_id) AS total_events
        FROM categories ca
        LEFT JOIN clubs c ON c.category_id = ca.category_id
        LEFT JOIN events e ON e.club_id = c.club_id
        GROUP BY ca.name ORDER BY ca.name
    """,
}

def measure(run):
    run()  # warm-up
    times = []
    rows = None
    for _ in range(5):
        start = perf_counter()
        rows = run()
        times.append((perf_counter() - start) * 1000)
    return rows, median(times)

with psycopg.connect(
    host=os.environ["DB_HOST"],
    port=os.getenv("DB_PORT", "5432"),
    dbname=os.environ["DB_NAME"],
    user=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
) as pg, duckdb.connect() as duck:
    with pg.cursor() as cur:
        # A consistent, read-only snapshot for both engines.
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        for table, query in exports.items():
            cur.execute(query)
            path = data_dir / f"{table}.csv"
            with path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([col.name for col in cur.description])
                writer.writerows(cur.fetchall())
            # Fixed, trusted table names; file path passed as a parameter.
            duck.read_csv(str(path), header=True).create(table)

        for name, sql in queries.items():
            def pg_run():
                cur.execute(sql)
                return cur.fetchall()

            pg_rows, pg_ms = measure(pg_run)
            duck_rows, duck_ms = measure(lambda: duck.execute(sql).fetchall())
            assert pg_rows == duck_rows, f"Different results: {name}"
            print(f"\n{name}")
            for row in pg_rows:
                print(row)
            print(f"PostgreSQL median: {pg_ms:.3f} ms")
            print(f"DuckDB median: {duck_ms:.3f} ms")

print("\nFive measured runs per query; snapshot loading excluded.")
print("PostgreSQL timing includes client/server transfer; DuckDB is in-process.")
print("Small seed data may not show a columnar speed advantage.")
