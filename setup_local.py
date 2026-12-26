"""Create a fresh local demo database and its restricted Django login.

Existing databases, accounts and .env files are never overwritten.
Run once after installing requirements.txt.
"""
from getpass import getpass
from pathlib import Path
import secrets

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parent
SQL_FILES = (
    "schema.sql", "seed.sql", "views_procedures_triggers.sql", "indexes_and_rbac.sql",
)


def install(db_name, owner, password, port):
    env_file = ROOT / ".env"
    if env_file.exists():
        raise RuntimeError(".env already exists. Use the existing setup; no changes made.")
    if not db_name or len(db_name.encode("utf-8")) > 63 or not all(
        c.isascii() and (c.isalnum() or c == "_") for c in db_name
    ):
        raise ValueError("Use a short database name containing only letters, numbers and underscores.")
    for name in SQL_FILES:
        if not (ROOT / "database" / name).is_file():
            raise FileNotFoundError(f"Missing database/{name}.")
    params = dict(host="127.0.0.1", port=port, user=owner, password=password,
                  connect_timeout=5, autocommit=True, options="-c timezone=Europe/Istanbul")
    app_user = "club_final_" + secrets.token_hex(5)
    app_password = secrets.token_urlsafe(32)

    # PostgreSQL creates the database outside a transaction.
    with psycopg.connect(dbname="postgres", **params) as conn:
        if conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)).fetchone():
            raise RuntimeError("That database already exists. Choose a different name; nothing was overwritten.")
        role = conn.execute("""
            SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls
            FROM pg_roles WHERE rolname = 'club_app'
        """).fetchone()
        if role and any(role):
            raise RuntimeError("Existing club_app role has unexpected privileges. Ask the database lead.")
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
    print(f"Created new database: {db_name}")

    with psycopg.connect(dbname=db_name, **params) as conn:
        for name in SQL_FILES:
            print(f"Installing {name}...")
            conn.execute((ROOT / "database" / name).read_text(encoding="utf-8-sig"), prepare=False)
        conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(app_user), sql.Literal(app_password)))
        conn.execute(sql.SQL("GRANT club_app TO {}").format(sql.Identifier(app_user)))
        # Only this newly created database is affected.
        conn.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(sql.Identifier(db_name)))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
            sql.Identifier(db_name), sql.Identifier(app_user)))

    with psycopg.connect(host="127.0.0.1", port=port, dbname=db_name, user=app_user,
                         password=app_password, connect_timeout=5) as conn:
        count, schema_create, member = conn.execute("""
            SELECT (SELECT COUNT(*) FROM users),
                   has_schema_privilege(current_user, 'public', 'CREATE'),
                   pg_has_role(current_user, 'club_app', 'USAGE')
        """).fetchone()
        if count != 25 or schema_create or not member:
            raise RuntimeError("Restricted-login verification failed; no .env written.")

    with env_file.open("x", encoding="utf-8") as out:
        out.write(
            f"SECRET_KEY={secrets.token_urlsafe(64)}\nDEBUG=True\n"
            f"ALLOWED_HOSTS=localhost,127.0.0.1\nDB_NAME={db_name}\n"
            f"DB_USER={app_user}\nDB_PASSWORD={app_password}\n"
            f"DB_HOST=127.0.0.1\nDB_PORT={port}\nHTTPS=False\n"
            "CSRF_TRUSTED_ORIGINS=\nTRUST_LOCAL_PROXY=False\n"
        )
    print("Setup complete. Restricted database login and .env created.")
    print("Start with: python manage.py runserver")


def main():
    if (ROOT / ".env").exists():
        print("This project already has a .env. Nothing was changed.")
        print("Start with: python manage.py runserver")
        return
    print("Student Club Management — first-time LOCAL setup")
    print("This creates a NEW database. Existing databases will not be changed.")
    db_name = input("New database name [student_club_final]: ").strip() or "student_club_final"
    owner = input("PostgreSQL admin username [postgres]: ").strip() or "postgres"
    port = input("PostgreSQL port [5432]: ").strip() or "5432"
    password = getpass("PostgreSQL admin password: ")
    try:
        install(db_name, owner, password, port)
    except (psycopg.Error, OSError, RuntimeError, ValueError) as exc:
        print(f"Setup stopped: {exc}")
        print("No existing database was overwritten. If a new database was created before")
        print("the failure, leave it intact and use another new name for a retry.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
