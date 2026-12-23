# Campus Clubs: user interface (frontend)

Django templates + CSS + a small amount of JavaScript. No extra libraries, no build step and **no new database tables**.
The interface is in English and works on phone screens.

## 1. Preview (no backend or database needed)

```bash
pip install -r requirements.txt
cd preview
python manage.py runserver
```

Open http://127.0.0.1:8000 in your browser. You can type anything as the password:

| Email | Role |
|---|---|
| student@example.edu | Student |
| officer@example.edu | Club officer |
| admin@example.edu | System administrator |

The data is sample data for the preview only (`preview/preview_site/sample_data.py`). Forms are submitted but nothing is saved. Real CRUD, password verification, the PostgreSQL connection and transaction tests are outside the scope of this ZIP.
There is no password check; the `preview/` folder is **not moved** into the real project.

## 2. File structure

```
templates/
  base.html               shared layout
  partials/               menu, status badge, event card, etc.
  auth/ account/          login, profile
  student/                clubs, events, registrations, announcements, attendance
  manage/                 club officer screens (also used by admin)
  sysadmin/               admin-only screens
  reports/                5 reports
  403.html 404.html
static/  css/ js/ fonts/
preview/                  for trial purposes only
```

## 3. Screens from the design document

| Code | Screen | Template |
|---|---|---|
| C01 | Login | auth/login.html |
| C02 | Profile, password | account/profile.html |
| C03 | Logout | "Log out" in the menu (POST) |
| S01 | Club list, detail | student/club_list.html, club_detail.html |
| S02 | Application, my memberships | student/club_detail.html, memberships.html |
| S03 | Events, registering | student/event_list.html, event_detail.html |
| S04 | My registrations, cancel | student/registrations.html |
| S05 | Announcements | student/announcements.html |
| S06 | Attendance history | student/attendance.html |
| O01 | My clubs, editing | manage/my_clubs.html, club_edit.html |
| O02 | Applications, members | manage/members.html |
| O03 | Event management | manage/events.html, event_form.html |
| O04 | Event registrations | manage/registrations.html |
| O05 | Announcement management | manage/announcements.html, announcement_form.html |
| O06 | Taking attendance | manage/attendance.html |
| A01 | Users | sysadmin/users.html, user_form.html |
| A02 | Categories | sysadmin/categories.html |
| A03 | Clubs | sysadmin/clubs.html, club_form.html |
| A04 | Memberships, assigning officers | sysadmin/memberships.html |
| A05 | Club records | manage/ screens (add and delete buttons are visible to admin) |
| A06, R01-R05 | Reports | reports/ |

## 4. Connecting to the backend (for the teammate writing the backend)

1. Copy the `templates/` and `static/` folders into the Django project; add them to `TEMPLATES["DIRS"]` and `STATICFILES_DIRS`.
2. Keep the URL names **the same** as in `preview/preview_site/urls.py`. The templates use `{% url 'name' id %}`.
3. Context processors: `request`, `messages` and your own function that returns the logged-in user:

```python
def current_user_context(request):
    # {"user_id": .., "name": .., "email": .., "role": ..} or None
    return {"current_user": get_logged_in_user(request)}
```

4. So that no extra tables are needed:

```python
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"
```

5. Report the result of an action with `messages.success(...)` / `messages.error(...)`. Send form errors
   as `errors = {"field_name": "message", "form": "general message"}`.
   To keep the form filled after an error, send the entered values back with the related object (e.g. `event`).
6. Form field names are the same as the column names. Extra fields: `password`, `new_password`, `confirm_password`. Following the JAD decision, `current_password` is not in the frontend form.
7. Send dates as `datetime` objects, not as text.

### Data each page expects

List items can be dictionaries or objects; keys are column names. Extra fields are in parentheses.

| URL name | Context |
|---|---|
| login | values, errors |
| profile | profile (name, email, role) |
| club_list | clubs (+category_name) |
| club_detail | club (+category_name), membership or None |
| event_list | events (+club_name, confirmed_count, places_left) |
| event_detail | event (+club_name, confirmed_count, places_left, has_started), registration or None (+can_cancel) |
| my_memberships | memberships (+club_name) |
| my_registrations | registrations (+event_title, start_at, can_cancel, can_register_again) |
| attendance_history | records (event_id, event_title, start_at, attended_at) |
| announcement_list | announcements (+club_name, author_name) |
| my_clubs | clubs (+category_name, member_count, pending_count) |
| manage_* (all) | club (+category_name) |
| manage_members | pending, members (+name, email) |
| manage_events | events (+confirmed_count, places_left, cancelled_count, attended_count, can_delete) |
| manage_event_create / edit | event, is_new (create only) |
| manage_registrations | event (+confirmed_count, places_left, cancelled_count, attended_count), registrations (+name, email, has_attendance), students (admin only) |
| manage_attendance | event, rows (registration_id, name, attendance_id, attended_at) |
| manage_announcements | announcements (+author_name) |
| manage_announcement_create / edit | announcement, is_new (create only) |
| user_list | users (+can_delete) |
| user_create / edit | user_obj, is_new (create only) |
| category_list | categories (+club_count) |
| admin_club_list | clubs (+category_name, can_delete) |
| admin_club_create / edit | club, categories, is_new (create only) |
| membership_list | memberships (+name, club_name), users, clubs |
| report_memberships | rows (club_name, category_name, member_count), categories, filters |
| report_places | rows (title, club_name, start_at, capacity, confirmed_count, places_left) |
| report_participation | rows (name, attended_count), filters (from, to) |
| report_activity | rows (club_name, event_count), filters (from, to) |
| report_attendance | rows (title, club_name, confirmed_count, attended_count, rate) |

If you use the Django ORM, extra fields such as `category_name` and `confirmed_count` must be produced with `annotate()`.
`can_delete`: `True` if there are no related rows (cancelled registrations also count as related).

## 5. Backend responsibilities

Hiding buttons is **not security**. The server must check the following on every request (section 5 of the document):
role and club permission, capacity (`SELECT FOR UPDATE`), duplicate applications/registrations, attendance for an unconfirmed registration,
date and status validity, password hashing.

## 6. SQL contract (verified)

The values below were verified against `03_schema.sql` from the Week 1 source ZIP. The original SQL file is kept unchanged for reference at `docs/reference/03_schema.sql`; no SQL is run to start the frontend.

| Column | Default values |
|---|---|
| users.role | student, officer, **admin** |
| clubs.status | active, inactive |
| memberships.membership_role | member, officer |
| memberships.status | pending, approved, rejected, withdrawn |
| event_registrations.status | confirmed, cancelled |

In line with the final JAD document:
- List screens have no out-of-scope search/filters; the R01, R03 and R04 report filters are kept.
- Club/event list cards have no membership/registration status badge; the club detail page has no event or announcement list.
- C02 has new password and confirm fields with a match check; there is no current password field.
- S02 is for students only; the A04 form has status; O03/O04 have four counters.
- All URL names are preserved. The real backend team must provide the four counters and the authorized context.

## 7. Tests and scope

```bash
python tests/test_preview.py
```

This test checks the pages of the 3 roles, template links, CSRF-protected POST form addresses, role restrictions, sample reports and counters. It does not cover a real backend, password verification or persistent CRUD.

Optional browser test: with Playwright and Chromium installed, run `python tests/browser_preview.py`. If needed, set the `CHROMIUM_PATH` environment variable to your Chromium executable. These packages are not needed to run the application. Test code and results are in `tests/` and `docs/`.

`preview/` is for testing/preview only. Only `templates/` and `static/` are moved into the real project; production URL/view integration is done with the existing backend. Real passwords, .env and seed data are not shared. `docs/reference/03_schema.sql` is the SQL source from the documents; it has not been changed and is not run automatically. `docs/FE_GOREV_KONTROLU.md` explains which tasks were verified at frontend level.
