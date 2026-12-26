# Frontend - Week 2 / Sprint 1 (Yasemin Yavuz, branch `frontend`)

Plain Django views + forms + templates, vanilla CSS and one small JS file. No new framework, no new tables,
no second user table. This package is the UI layer; it runs on its own with a mock data layer and is
prepared to be connected to the real Backend views (FE-05).

## Status of the Week 2 tasks

| Task | Status | Notes |
|---|---|---|
| FE-01 base layout, role menus, C01/C03 login/logout, placeholders | Done | Menus per role; later screens (S03-S06, C02, R01-R05, O04, O06) already open a safe placeholder page. |
| FE-02 S01, S02, O01, O02 | Done on mock data | Club cards and detail, apply / withdraw / reapply, officer edit of name and description, approve / reject. |
| FE-03 A01-A04, A05/O03 | Done on mock data | One shared table and one shared form template. Delete is hidden and explained when a row is referenced. |
| FE-04 form fields and validation | Done | Limits in `ui/constants.py`. Client messages (`static/ui/js/ui.js`) plus server and data-layer checks. Password hash is never shown or prefilled. |
| FE-05 connect to BE views, remove mock | **Not done: needs the BE views and the live DB** | `ui/services.py` defines the exact methods to implement. See "Connecting to the backend". |
| FE-06 04_Sprint1_Demo_Log.pdf | **Draft only** | Structure and expected results are ready; live SELECT outputs and real JAD feedback must be added from the real run. |

## Run it

```bash
cd 03_Source_Code
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver                              # http://127.0.0.1:8000/
python manage.py test ui                                # 49 tests, no database needed
```

Mock accounts (password for all: `Password1`):

| Role | Email |
|---|---|
| Admin | admin@club.test |
| Officer (Robotics Club) | officer1@club.test |
| Officer (Photography Club) | officer2@club.test |
| Student | student1@club.test, student2@club.test, student3@club.test, student4@club.test |

Mock data lives in memory and resets when the server restarts. These accounts exist only in the mock layer.

## Merge into the team project

1. Copy the `ui/` folder into the team project (branch `frontend`).
2. In the team `settings.py` add the three items marked `UI APP` in `config/settings.py`:
   `"ui"` in `INSTALLED_APPS`, `"ui.middleware.CurrentUserMiddleware"` in `MIDDLEWARE` (after the session and message
   middleware), and `"ui.context_processors.ui_menu"` in the template context processors.
   Also set `CSRF_FAILURE_VIEW = "ui.views.csrf_failure"` and `UI_DATA_BACKEND`.
3. Include the URLs: `path("", include("ui.urls"))`. If the team already has working URLs or JSON APIs, keep them and
   only change the paths in `ui/urls.py`; templates use URL names (`ui:...`), not hard-coded paths.
4. Real `.env` and passwords never go to Git (`.gitignore` is included).

## Screens and URLs

| Code | URL | Roles |
|---|---|---|
| C01 / C03 | `/login/`, `/logout/` (POST) | all |
| S01 | `/clubs/`, `/clubs/<id>/` | logged in (students see active clubs only) |
| S02 | `/my/memberships/` (+ withdraw / reapply, POST) | student |
| O01 / O02 | `/manage/clubs/` (officer: assigned clubs), `/manage/clubs/<id>/` | officer (own clubs), admin |
| A01 | `/manage/users/` | admin |
| A02 | `/manage/categories/` | admin |
| A03 | `/manage/clubs/` | admin |
| A04 | `/manage/memberships/` (includes officer assignment) | admin |
| A05 / O03 | `/manage/events/` | officer (own clubs), admin |
| Placeholders | `/profile/`, `/events/`, `/my/registrations/`, `/announcements/`, `/my/attendance/`, `/reports/`, `/manage/events/<id>/registrations/`, `/manage/events/<id>/attendance/` | role-checked |

Every write is a POST with a CSRF token, checked on the server by role and by object (a student only changes own
memberships, an officer only manages clubs assigned to them). A new URL contract with Berra is only needed for the rows above; paths are suggestions and easy to rename.

## Assumptions to confirm against `01_schema_updated.sql`

I did not have the schema, the Week 1 wireframes/mapping or the existing code, so field names come from the task plan.
Please check each line; everything is centralised so a mismatch is a small edit.

| Assumption | Where to change |
|---|---|
| users: full_name (100), email (254, unique), role in student/officer/admin, password stored only as hash | `constants.py`, `forms.UserForm` |
| categories: name (100, unique) only | `forms.CategoryForm` |
| clubs: name (100, unique), description, category_id, status active/inactive, **officer stored as `officer_id`** | `forms.ClubForm`, `services.assign_officer` |
| memberships: user_id, club_id, status pending/active/rejected/withdrawn, unique (user, club) | `constants.MEMBERSHIP_STATUSES` |
| events: club_id, title (150), description, event_date (date), location (100), capacity > 0 (UI max 100000) | `forms.EventForm`, `constants.py` |
| Officer assignment may instead live in the memberships table; if so only `clubs_of_officer` and `assign_officer` change | `services.py` |
| UI language is English (wireframe labels such as Present / Not marked are English) | templates, forms |

## Connecting to the backend (FE-05)

`ui/services.py` holds `MockBackend` (current) and `DjangoBackend` (empty skeleton). Views only call `get_backend()`.

1. Implement the same methods in `DjangoBackend`, one table at a time, as each BE-04..06 view becomes ready:
   `authenticate, get_user, list, get, create, update, delete, usage, clubs_of_officer, assign_officer,
   list_memberships, find_membership, apply_to_club, withdraw_membership, reapply_membership, decide_membership`.
2. Translate database errors into `BackendError(message, field)` so the UI keeps readable messages:
   UNIQUE -> "A user with this email already exists." (field `email`), CHECK -> "Capacity must be a whole number greater than 0." (field `capacity`),
   FK RESTRICT -> "Cannot delete: still used by ...". `usage(table, id)` should return the same text so the Delete button stays hidden for referenced rows.
3. Keep `UI_DATA_BACKEND=ui.services.MockBackend` until a table is live; then switch (environment variable, no code change) and delete the mock data.
4. Live test list (each must show a readable message, then match in pgAdmin):
   create / edit / delete for users, categories, clubs, memberships, events; duplicate email; duplicate membership;
   capacity 0; delete a category used by a club; apply twice; approve then reject the same request; wrong-role URL access.

## Test coverage (`python manage.py test ui`)

Login and logout, safe redirects, CSRF enforcement, role and object permissions for student / officer / admin,
membership state changes, CRUD plus validation for all five entities, UNIQUE / CHECK / FK-RESTRICT behaviour,
password never rendered, and a link crawler that opens every menu item and every link for each role (no broken links).
Client-side messages were also checked in a real browser (empty submit, capacity 0, invalid email, short password; no sideways scroll at 390 px width).

## Not included on purpose

Charts or exports, extra screens, new tables or triggers, Bootstrap or any other framework, and any live-database result
(those come from the real run in the demo log).
