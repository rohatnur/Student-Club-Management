# Student Club Management — Week 2, Sprint 1

CNG 311 — Database Systems and Applications

Django, PostgreSQL, HTML, CSS and JavaScript. The project uses the original
eight database tables and supports CRUD for users, categories, clubs,
memberships and events. Event registration, attendance, announcements and
reports are planned for later sprints.

## 1. Database setup

Create a new, empty PostgreSQL database called `student_club_demo` in pgAdmin.
Open its Query Tool and run `database/schema.sql`, followed by
`database/seed.sql`. The two SQL files in the outer submission folder are
identical to these files. Do not run the schema on a database with data you
need to keep: it drops and recreates the project tables.

Expected: 8 tables and 210 seed records. Do not load the seed twice into the
same schema. The Week 2 project uses the original SQL seed script, which
satisfies the seeding requirement. See docs/REVIEW_GUIDE.md.

## 2. Windows setup

Open `03_Source_Code` in VS Code. Run these commands in PowerShell using
Python 3.12 or a compatible installed Python version:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

If Python 3.12 is not installed but a compatible Python is available, use
`py -m venv .venv`. If .env already exists, keep it instead of copying again.

In .env, set SECRET_KEY to the generated key and DB_PASSWORD to your local
PostgreSQL password. Check DB_NAME, DB_USER, DB_HOST and DB_PORT.
DB_NAME is a variable key; set its value to the exact database name created
in pgAdmin. Run `manage.py db_identity` to confirm the actual database,
user, host and port without exposing the password.
Do not run Django migrations or createsuperuser; the existing SQL schema
and seed are used. Never commit .env.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000.

If Windows blocks the psycopg binary module and PostgreSQL 18 is installed
at the standard location, the official Python implementation can use the
installed PostgreSQL client library. Run the following in the same terminal,
then start the server again:

```powershell
$env:PSYCOPG_IMPL = "python"
$env:Path = "C:\Program Files\PostgreSQL\18\bin;$env:Path"
.\.venv\Scripts\python.exe -c "import psycopg; print(psycopg.pq.__impl__)"
```

Do not disable Windows security. If the installation path differs, use the
actual PostgreSQL bin directory.

## 3. Demo accounts

| Role | Email | Password |
|---|---|---|
| Administrator | admin@example.com | Demo1234 |
| Club officer | officer1@example.com | Demo1234 |
| Student | student1@example.com | Demo1234 |

These accounts are for local demonstrations only. Passwords are stored as
PBKDF2 hashes. This version is not configured for public deployment.

## 4. Project structure

- clubs/: models, forms, views, URLs, access checks and database operations.
- config/: application settings and main URLs.
- templates/ and static/ui/: interface and form feedback.
- database/: schema, seed and SQL tests.
- tests/: automated integration tests.
- docs/TEST_RESULTS.txt: recorded automated test results for Sprint 1.

Django ORM uses parameterized database operations. Write requests use POST,
CSRF protection and server-side role checks. Validation and database errors
are displayed as readable messages.

## 5. Testing

For repeatable automated tests, create two separate empty databases called
student_club_core_test and student_club_seed_test. Do not load the schema or
seed into them first.

```powershell
$env:DB_NAME = "student_club_core_test"
.\.venv\Scripts\python.exe manage.py verify_sprint1
$env:DB_NAME = "student_club_seed_test"
.\.venv\Scripts\python.exe manage.py verify_seeded_sprint1
Remove-Item Env:DB_NAME
```

The scripts refuse to run against databases that already contain project
tables. Use new empty test databases when repeating the tests.
The follow-up verification covers 19 integration tests, including five additional name/permission checks, and SQL sections 1–18 on separate fresh databases. See docs/REVIEW_TEST_RESULTS.txt for the latest actual results and docs/REVIEW_GUIDE.md for the instructor demo.
The manual demonstration is documented separately in the Sprint 1 Demo Log.

## Instructor follow-up review

See docs/REVIEW_GUIDE.md for Q1–Q6 and database/demo_checks.sql for read-only
pgAdmin verification. See docs/REVIEW_TEST_RESULTS.txt for the new run.

This archived Week 2 snapshot is independent of the Final Sprint source at the repository root.
The older top-level TEST_RESULTS.txt is retained as historical evidence; the current follow-up log
is in 03_Source_Code/docs/REVIEW_TEST_RESULTS.txt.
