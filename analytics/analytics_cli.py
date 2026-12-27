"""Windows-compatible DuckDB CLI benchmark for the final student club project.

Reuse the exact exports and two SELECTs in analytics.py (no import of _duckdb).
Compare engine-reported EXPLAIN ANALYZE times, not Python wall-clock timings.
Neither the PostgreSQL database nor the original source files are modified.
"""

import ast
import csv
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from statistics import median

import psycopg
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
config = dotenv_values(ROOT / ".env")
source = ast.parse((HERE / "analytics.py").read_text(encoding="utf-8"))
constants = {
    node.targets[0].id: ast.literal_eval(node.value)
    for node in source.body
    if isinstance(node, ast.Assign)
    and len(node.targets) == 1
    and isinstance(node.targets[0], ast.Name)
    and node.targets[0].id in {"exports", "queries"}
}
exports = constants["exports"]
queries = constants["queries"]
if set(exports) != {"events", "clubs", "categories"} or len(queries) != 2:
    raise RuntimeError("Unexpected analytics.py structure.")

local_appdata = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
links = local_appdata / "Microsoft" / "WinGet" / "Links" / "duckdb.exe"
packages = local_appdata / "Microsoft" / "WinGet" / "Packages"
candidates = [
    os.environ.get("DUCKDB_CLI"), shutil.which("duckdb"), str(links)
]
candidates += [str(p) for p in packages.glob("DuckDB.cli*/**/duckdb.exe")]
exe = next((p for p in candidates if p and Path(p).is_file()), None)
if not exe:
    raise RuntimeError("DuckDB CLI not found. Install DuckDB.cli via winget.")

def run_cli(args, sql=None):
    result = subprocess.run(
        [exe, *args], input=sql, capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=120
    )
    if result.returncode != 0:
        raise RuntimeError("DuckDB CLI error: " + result.stderr.strip())
    return result.stdout

def literal(path):
    return "'" + path.as_posix().replace("'", "''") + "'"

def pg_execution_ms(cur, query):
    cur.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + query)
    plan = cur.fetchone()[0]
    if isinstance(plan, str):
        plan = json.loads(plan)
    return float(plan[0]["Execution Time"])

print("Student Club Management - OLTP vs. OLAP benchmark")
print("DuckDB CLI:", run_cli(["--version"]).strip())
snapshot_dir = HERE / "snapshots"
snapshot_dir.mkdir(exist_ok=True)

with tempfile.TemporaryDirectory(dir=snapshot_dir) as tmp:
    temp = Path(tmp)
    with psycopg.connect(
        host=config.get("DB_HOST", "127.0.0.1"),
        port=config.get("DB_PORT", "5432"),
        dbname=config["DB_NAME"], user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        options="-c timezone=Europe/Istanbul",
    ) as pg, pg.cursor() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        cur.execute("SHOW server_version")
        print("PostgreSQL:", cur.fetchone()[0])
        print("Database:", config["DB_NAME"])
        statements = []
        print("Read-only snapshot:")
        for table, sql in exports.items():
            cur.execute(sql)
            rows = cur.fetchall()
            path = temp / (table + ".csv")
            with path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([c.name for c in cur.description])
                writer.writerows(rows)
            print(f"  {table}: {len(rows)} rows")
            statements.append(
                f"CREATE TABLE {table} AS SELECT * FROM read_csv_auto({literal(path)}, header=true);"
            )

        expected = []
        for i, (name, sql) in enumerate(queries.items()):
            sql = sql.strip().rstrip(";")
            cur.execute(sql)  # warm-up and result set
            rows = cur.fetchall()
            pg_times = [pg_execution_ms(cur, sql) for _ in range(5)]
            output = temp / f"result_{i}.csv"
            # The identical SELECT returns results before its measured runs.
            statements.append(f"COPY ({sql}) TO {literal(output)} (HEADER, DELIMITER ',');")
            statements.extend(["EXPLAIN ANALYZE " + sql + ";"] * 5)
            expected.append((name, rows, pg_times, output))

        plans = run_cli(
            ["-batch", "-bail", "-csv", "-noheader", ":memory:"],
            "\n".join(statements) + "\n",
        )
        seconds = re.findall(r"Total Time:\s*([0-9.]+)\s*s", plans)
        if len(seconds) != 10:
            raise RuntimeError(f"Expected 10 DuckDB execution timings; found {len(seconds)}.")
        duck_times = [float(s) * 1000 for s in seconds]

        for i, (name, rows, pg_times, output) in enumerate(expected):
            with output.open(newline="", encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                next(reader)
                actual = list(reader)
            pg_as_text = [[str(x) for x in row] for row in rows]
            if sorted(pg_as_text) != sorted(actual):
                raise RuntimeError(f"Different results: {name}")
            times = duck_times[5 * i: 5 * (i + 1)]
            print("\n" + name)
            for row in rows:
                print("  " + " | ".join(map(str, row)))
            print("PostgreSQL/DuckDB result match: PASS")
            print("PostgreSQL runs (ms):", ", ".join(f"{t:.3f}" for t in pg_times))
            print("DuckDB runs (ms):    ", ", ".join(f"{t:.3f}" for t in times))
            print(f"PostgreSQL median: {median(pg_times):.3f} ms")
            print(f"DuckDB median:     {median(times):.3f} ms")

print("\nFive measured runs per query; snapshot loading and client startup excluded.")
print("PostgreSQL EXPLAIN Execution Time vs. DuckDB EXPLAIN ANALYZE Total Time.")
print("Engine-reported timing methods differ slightly; small seed data may not favor DuckDB.")
print("Both queries returned identical results. Read-only PostgreSQL snapshot; no writes.")
