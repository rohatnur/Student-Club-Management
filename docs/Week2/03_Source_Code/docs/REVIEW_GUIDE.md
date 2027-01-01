# Week 2 – Instructor review: backend demo (Q1–Q6)

Use a separate local database, not the final project or hosted database.
The commands below assume a Windows PowerShell terminal opened in
`03_Source_Code`. Requirements and setup are in README.md.

## Q1 – Create the database with schema.sql

1. In pgAdmin, connect to your PostgreSQL server; right-click Databases >
   Create > Database. Name it `student_club_demo` (or another unused name).
2. Right-click that new database, open Query Tool, then run:
   `SELECT current_database();` – it must show the database you created.
3. Open and execute all of `database/schema.sql` (outer file
   `01_schema_updated.sql` is identical). It creates eight tables, their
   primary and foreign keys, constraints and indexes. Check COMMIT.
   The schema drops existing project tables; never run it on important data.
4. Run the identity/table-list queries at the top of
   `database/demo_checks.sql`. The eight tables must exist.

## Q2 – Populate with the original SQL seed

The instructor sheet allows a SQL seed or a Python/Faker script. This
project uses SQL, not a Python data-seeding script.

1. After Q1, stay in the Query Tool of the same fresh database.
2. Open and execute all of database/seed.sql (identical to 02_seed.sql).
3. Check COMMIT and run the row-count SELECT statements in demo_checks.sql:
   25 users, 15 categories, 20 clubs, 40 memberships, 20 events,
   40 event registrations, 20 announcements and 30 attendance records (210 total).
4. Parent records precede dependent records; the script includes different
   statuses, past/future events and capacity boundary cases.
5. To repeat the complete rebuild, use a disposable database, run schema.sql
   again and then seed.sql. Do not seed twice into an already populated schema.

## Q3 – Database credentials and matching the name

Copy .env.example to .env only if .env does not already exist:
```powershell
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

Enter your local PostgreSQL settings in .env (not in source code or Git):
```dotenv
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=student_club_demo
DB_USER=postgres
DB_PASSWORD=<your actual local PostgreSQL password>
SECRET_KEY=<generated random key>
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
HTTPS=False
```
If your actual database has another name, put that exact name after DB_NAME=.
Use your actual PostgreSQL server, port and login. Do not enter the placeholders.
DB_NAME is the environment variable's key, not the name of the database.
config/settings.py lines 8–16 load .env and read the value; lines 56–65
configure Django's PostgreSQL driver. The driver connects to the specified
host/port, authenticates the role, and requests the database with that name.
PostgreSQL rejects invalid credentials, a missing database or missing access.
Environment variables already set in PowerShell take priority over .env;
remove stale DB_NAME overrides with `Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue`.
Do not show passwords in screenshots.

```powershell
.\.venv\Scripts\python.exe manage.py db_identity
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver
```

In pgAdmin, execute `SELECT current_database(), current_user, inet_server_port();`.
Compare the actual database and port with db_identity output. Open
http://127.0.0.1:8000 and log in with a seeded demo account (README).

## Q4 – Show frontend/backend connection (category as example)

- config/urls.py includes clubs.urls.
- templates/sysadmin/categories.html lines 5–9: POST form, URL by
  name category_create, name field, CSRF token.
- clubs/urls.py lines 37–40: resolves /admin/categories/new/ to category_save.
- clubs/screens.py lines 369–383: access, POST, CategoryForm(request.POST),
  is_valid(), transaction.atomic(), save_form(), message, redirect.
- clubs/services.py lines 44–49: Django ORM creates or updates the row.
- clubs/models.py: Category maps to the categories table (managed=False).
- clubs/screens.py lines 364–366: GET reads records with ORM and render().
- templates/sysadmin/categories.html lines 14–23: for-loop displays actual
  category records; the browser receives HTML.
- templates/base.html and templates/partials/navigation.html provide the
  linked role-specific navigation. Server-side rendering is used; no separate
  REST/JSON API is needed for this prototype.

## Q5 – SQL injection and error handling

- Show clubs/services.py: objects.create(**data), obj.save(update_fields=...).
  ORM binds user input as values, instead of inserting user text in SQL.
- Show clubs/screens.py: form.is_valid and transaction.atomic, with
  IntegrityError caught outside atomic. Validation failures produce messages.
- Show clubs/errors.py lines 4–26: SQLSTATE 23505 (unique), 23503 (FK),
  23514 (CHECK), 23502 (NOT NULL) become user-friendly messages.
- Show schema.sql: PostgreSQL enforces constraints even if a form is bypassed.
- Show tests/integration.py test_category_crud_injection_fk and duplicate
  user/event and CSRF tests. No SQL string concatenation with user input.
  CSRF and role checks are separate from SQL injection prevention.
- Demo: create an account with admin@example.com (already exists). The
  backend rejects the duplicate; SELECT COUNT(*) FROM users WHERE
  email='admin@example.com' still returns 1. Do not select password_hash.

## Q6 – CRUD and committed persistence

Admin: Users, Categories, Clubs, Memberships. An officer can manage
events in a club for which they have approved officer membership.
Use demo_checks.sql during the live browser demo, executing each entity's
SELECT before and after creating, changing and deleting the row.
Suggested scratch records: Review Culture (rename to Review Culture Updated);
review.student@example.test; Review Club; Review Workshop.
For membership use student1@example.com / Music Club: student requests,
officer1 approves, admin deletes. The membership row links user_id and
club_id (junction table); the UNIQUE pair prevents duplicates.
Create/delete dependent records in safe order (membership and event before
club, club before category, and membership before user). Some seeded
records intentionally cannot be deleted due to FK protection.
For each entity read the updated UI list (GET) and compare independent
pgAdmin SELECT results. A success message alone does not prove persistence.

Separate automated checks:
```powershell
$env:DB_NAME = "student_club_core_test"
.\.venv\Scripts\python.exe manage.py verify_sprint1
$env:DB_NAME = "student_club_seed_test"
.\.venv\Scripts\python.exe manage.py verify_seeded_sprint1
Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue
```
Create each test database empty first (no schema/seed). Test commands
reject existing tables. The seeded command runs the original schema.sql and seed.sql.
These are local test checks, not a substitute for demonstrating the browser.

### Source map for each CRUD entity (Q6)

All URLs are defined in clubs/urls.py. The view functions below are in
clubs/screens.py. All create/update flows call clubs/services.py save_form()
(or a scoped membership workflow); delete_row() uses an atomic ORM delete.
The models in clubs/models.py map to the eight SQL-created database tables.

| Entity | Template(s) | URL names | View(s) |
|---|---|---|---|
| Users | sysadmin/users.html, user_form.html | user_list, user_create, user_edit, user_delete | user_list, user_form, user_delete |
| Categories | sysadmin/categories.html | category_list, category_create, category_update, category_delete | category_list, category_save, category_delete |
| Clubs | sysadmin/clubs.html, club_form.html | admin_club_list, admin_club_create, admin_club_edit, admin_club_delete | admin_club_list, admin_club_form, admin_club_delete |
| Memberships | sysadmin/memberships.html, student/club_detail.html, manage/members.html | membership_list, membership_create, membership_update, membership_delete, membership_apply, manage_membership_decide | membership_list, membership_save, membership_delete, membership_apply, manage_membership_decide |
| Events | manage/events.html, event_form.html | manage_events, manage_event_create, manage_event_edit, manage_event_delete | manage_events, manage_event_form, manage_event_delete |

In forms.py, ClubForm uses a ModelChoiceField for the category. MembershipForm
uses ModelChoiceField for both the user and club. The form selects existing
records; their IDs are stored in the PostgreSQL foreign-key columns.
These are real relations, not separate strings copied into each record.


## Follow-up: role scope and input validation

The Week 2 prototype has application-level access rules. This is not the
final sprint's PostgreSQL restricted account/RBAC implementation.

- Student: own profile, active clubs/upcoming events, own membership requests
  and withdrawal of own pending member applications. No admin or officer URLs.
- Officer: own profile and read pages; approved officer assignment is required
  for each managed club. Can edit only club name/description, approve/reject
  pending member applications, and perform event CRUD for that club. No
  system-wide admin operations.
- Administrator: system-wide users/categories/clubs/memberships CRUD and
  event management. Cannot delete or demote own account. Remove officer
  assignments before changing an officer's account role.

Show clubs/access.py require_roles() and assigned_club_ids(), then
clubs/screens.py scope_clubs(), club_scope(), membership_apply(),
membership_withdraw(), manage_membership_decide(), manage_event_form()
and clubs/services.py save_form(). The POST fields and object IDs are
validated or scoped on the server; hiding a navigation button is not security.
The final membership status update now includes the same club/member filter.

Full name validation: clubs/forms.py ProfileForm.clean_name() accepts
Unicode letters and spaces only after normalizing accented characters.
UserForm inherits ProfileForm, so the same validation is used in admin
create/edit and profile update. E.g. Çağla Öztürk succeeds, Arda'Çelik or
Arda42 fails. This is the project's name rule, not SQL injection protection.
Real names with punctuation may be rejected; other fields are unchanged.

### Optional new manual browser screenshots on your computer
Use a separate database populated by seed.sql, start
runserver and log in with the demo accounts listed in README.md.
1. Admin > Users > Create account. Enter Arda'Çelik, an unused demo email,
   a valid example password, and student role. Submit. Screenshot the
   "Full name must contain only letters and spaces." field error; use pgAdmin
   to query COUNT(*) for that email (expected 0). Do not show a real password.
2. Student login > open http://127.0.0.1:8000/admin/users/ directly. Screenshot
   "You do not have access to this page". No admin action should be possible.
3. Officer > My clubs. Screenshot the assigned clubs listing. As the officer,
   try managing a different club ID at /manage/clubs/<club_id>/. Screenshot
   the 404 page. Use a real unassigned club ID from pgAdmin.
4. If requested, show Category creation/rename/deletion from the admin
   browser alongside direct pgAdmin SELECTs using the same DB_NAME.
The revised report uses actual source snapshots and HTTP/SQL test output;
the older manual UI screenshots are preserved. These extra browser shots
would supplement it, not replace the completed verification.
