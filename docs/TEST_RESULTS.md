# Frontend preview test results — 18 December 2026

Tested using Python 3.12, Django 5.2.20 and headless Chromium.
No actual production backend, database connection or password verification was supplied.
All test records and screenshots are mock/preview data.

| Test | Result |
|---|---|
| Django manage.py check | PASS: no issues (0 silenced) |
| JavaScript syntax (node --check static/js/app.js) | PASS |
| Student navigation | PASS: 15 unique pages, 25 POST forms including logout |
| Officer navigation | PASS: 33 unique pages, 54 POST forms including logout |
| Administrator navigation | PASS: 76 unique pages, 160 POST forms including logout |
| Local link crawl | PASS: 124 role/page combinations |
| Distinct non-logout source/action POST combinations | PASS: 115 preview submissions |
| CSRF rejection, unauthorized pages, mismatched club/event, 404, logout only POST | PASS for exercised preview routes |
| Report category/date-range, officer scoping, places left and N/A | PASS against coherent mock records |
| Chromium (actual browser): student/officer/admin, mobile menu, full event disabled, form submission, password match, date and capacity validation, report N/A | PASS; no uncaught JS exceptions |
| Original 58 URL names | PASS: preserved |
| Original 03_schema.sql | PASS: byte-for-byte identical |

Form submissions in the preview return a notice and deliberately do not store anything.
The test harness submits empty payloads to the no-op endpoints to verify wiring/CSRF and redirect; this does NOT prove server-side input validation or CRUD.
The browser test checks real native and JS validation for the listed form fields.

## Not tested — requires the team's real backend and database

- Real email/password authentication and hashed password updates.
- PostgreSQL persistent insert/update/delete/select round-trip, constraints, duplicate/foreign-key error responses.
- Concurrent last-place booking using transactions, real RBAC and live report SQL.
- Final live workflow, Git push, actual lab feedback and Sprint demo.

Run the tests from the extracted project root:
```bash
pip install -r requirements.txt
python tests/test_preview.py
cd preview
python manage.py check
python manage.py runserver
```

Optional browser test: install Playwright and a Chromium binary separately; run `python tests/browser_preview.py` at the root, setting CHROMIUM_PATH to your Chromium executable if needed. Its output screenshots are stored in docs/preview_screenshots.
