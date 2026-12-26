# Student Club Management — Quick start (Week 1–5)

Django 5.2, PostgreSQL and HTML/CSS/JavaScript. Eight project tables, no additional Django-managed user table. The integrated code is the approved main branch after the merge is reviewed. The historical backend, database and frontend branches remain available.

## 1. Download
Clone the repository or download the ZIP of main. Open the directory containing manage.py in VS Code. The repository must be accessible to your GitHub account if it is private.

## 2. Database
In pgAdmin, create a new empty database named student_club_final_demo. Run database/schema.sql, then database/seed.sql in that database's Query Tool. The schema script drops project tables, so never run it on data you need. Expect eight tables and 210 seed rows.

## 3. Python setup (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

Copy the generated key into SECRET_KEY in .env. Set DB_NAME=student_club_final_demo and DB_PASSWORD to your local PostgreSQL password. Check DB_USER, DB_HOST and DB_PORT. Keep DEBUG=True, HTTPS=False, ALLOWED_HOSTS=localhost,127.0.0.1 for a local-only test. Never commit .env. Do not run migrate or createsuperuser; the project uses the supplied SQL schema and seed.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000/.

Demo accounts (local only): student1@example.com, officer1@example.com, admin@example.com. Each initial password is Demo1234. Do not expose these default credentials on a public deployment.

## 4. Test
Create two separate new EMPTY PostgreSQL databases ending in _test, e.g. club_regression_test and club_seed_test. Do not apply SQL files to them manually.

```powershell
$env:DB_NAME="club_regression_test"
.\.venv\Scripts\python.exe manage.py verify_week4
$env:DB_NAME="club_seed_test"
.\.venv\Scripts\python.exe manage.py verify_week5
Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue
```

Expected: 32 regression checks plus the seeded workflow and SQL checks. Use new empty test database names if repeating. User reported successful local testing of the integrated ZIP; raw Windows logs were not supplied. Deployment is a separate step, not yet completed. See the Turkish README and docs/FINAL_INTEGRATION_TR.md for details.
