# Student Club Management – Database

PostgreSQL, 8 project tables, 38 columns. The Week 1 schema is unchanged.
No new table or trigger has been added.

## Week 2 – setup

Use pgAdmin and a fresh empty database for SQL testing. In the connected project use student_club_demo for live demonstration; never run the destructive rebuild on a database with records you need.
schema.sql deletes and recreates the eight project tables. **Do not run it on a database containing data you need.**

1. Open Query Tool for student_club_test. Run `SELECT current_database();`.
2. Open and run schema.sql (all lines). Expected: COMMIT.
   DROP IF EXISTS notices on an empty database are normal.
3. Open and run seed.sql (all lines). Expected: COMMIT.
4. Open tests.sql. Run sections 1–4 and check the SELECT results individually.
5. Repeat steps 2–4 to verify the clean rebuild. Do not run seed twice without schema.
6. Run negative tests 5–16 separately. For each test select only BEGIN and the INSERT/UPDATE/DELETE (not ROLLBACK), press F5; check the expected error. Then execute ROLLBACK separately. Run tests 17 (CRUD) and 18 (cancellation and capacity) in their transactions and roll them back. Rerun sections 1–4; row counts should be unchanged.

Expected data:
| Table               | Rows |
|---------------------|-----:|
| users               |   25 |
| categories          |   15 |
| clubs               |   20 |
| memberships         |   40 |
| events              |   20 |
| event_registrations |   40 |
| announcements       |   20 |
| attendance          |   30 |
| Total               |  210 |

Expected constraints: 8 PK, 9 FK, 6 UNIQUE, 7 explicit CHECK, 6 extra FK indexes.
The NOT NULL rules are separate. PK and UNIQUE indexes are automatic.
Serial values are assigned by PostgreSQL: seed assumes a fresh schema.

## Demo users (local test only)

### Demo Accounts
The following demo accounts are created by seed.sql.

| Role    | Email                | Password   |
|---------|----------------------|------------|
| Admin   | admin@example.com    |  Demo1234  |
| Officer | officer1@example.com |  Demo1234  |
| Student | student1@example.com |  Demo1234  |

Other seed users have the same demo password. These are not production passwords.
The password_hash values use Django's PBKDF2-SHA256 format. Backend must use
check_password for verification and make_password on new/changed passwords.
Do not send hashes to the frontend.

## Backend handoff

Berra connects Django to the same eight tables and manages credentials in a local .env.
Example variable names: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD (agree with settings.py).
No real credentials in Git. Use PostgreSQL on localhost:5432 if using the existing local server.
Each teammate can install their own fresh test copy with schema.sql and seed.sql.
Do not create a second application users table. Agree Django-managed technical tables separately.

Allowed values:
- users.role: student, officer, admin
- clubs.status: active, inactive
- memberships.membership_role: member, officer
- memberships.status: pending, approved, rejected, withdrawn
- event_registrations.status: confirmed, cancelled

FKs use ON DELETE RESTRICT. Backend must display constraint errors clearly.
Use Django ORM or parameterized SQL for all user input. No SQL string concatenation.
Cancellation/withdrawal normally changes status rather than deleting records.

## Later sprints

The original Rohat archive also contains functions.sql (Week 3) and reports.sql
(Week 4). They are intentionally not installed in this Week 2-only application.
Retain the original Rohat archive for later work.

## Week 2 submission and final integration

The Week2_Teslim folder contains the two required SQL files under the teacher's names.
The database folder is for Git. Keep the root project README and merge setup instructions there.
For Week 2 only schema.sql, seed.sql, tests.sql and README.md are included. Keep the later scripts in Rohat’s original archive.

The existing Sprint 1 Demo Log contains the team’s UI and database evidence. For the instructor review, use demo_checks.sql to check changes in pgAdmin. In pgAdmin use SELECT * FROM users/categories/clubs/events/memberships (one table at a time), optionally filter by the ID of the row changed via UI. Capture actual before/after output and the UI constraint-error message. Do not expose password_hash in screenshots; use SELECT user_id, name, email, role FROM users.
For the final package include app source or Git link, .env.example, README and real Demo Log/JAD notes from team. This database ZIP is not the entire group submission.


For the database identity check and SQL demo, see ../docs/REVIEW_GUIDE.md.
