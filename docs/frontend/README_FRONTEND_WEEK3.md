# Frontend - Week 3 / Sprint 2 (Yasemin Yavuz, branch `frontend`)

Scope: **FE-07** (event registrations) and **FE-08** (announcements). Django templates, the existing CSS and
the existing JS only. No new framework, no new table, no redesign. Week 4 work (attendance, reports) is not included.

## Status

| Task | Status | What is in it |
|---|---|---|
| FE-07 | Done, tested on PostgreSQL | Register / Cancel / Register again and places left on the event list and the event page; "My registrations" page; officer and admin registration list per event with counters |
| FE-08 | Done, tested on PostgreSQL | Announcements on the club page (all roles); officer/admin Announcements tab with list, create, edit and delete; the author is never chosen by hand |

## Files (same paths as the Week 2 project, so they can be copied over it)

New: `templates/student/registrations.html`, `templates/manage/registrations.html`,
`templates/manage/announcements.html`, `templates/manage/announcement_form.html`.

Changed: `templates/partials/navigation.html` (student: My registrations), `templates/partials/club_tabs.html`
(Announcements tab), `templates/partials/ticket.html`, `templates/student/event_list.html`,
`templates/student/event_detail.html`, `templates/student/club_detail.html`, `templates/manage/events.html`
(Registrations button), `static/ui/css/main.css` (one block added at the end, no earlier rule changed),
`static/ui/js/ui.js` (`data-once`: a double click sends one request).

Not changed: `base.html`, `login`, `profile`, all Week 2 admin and officer screens, `clubs/*.py`, SQL files.

## Merge steps

1. Make sure your branch equals `main` (the Week 2 delivery) before you start.
2. Copy the files in `03_Source_Code/` over the same paths in the project. Nothing in `clubs/` changes on the frontend side.
3. The templates need the URL names listed below. They exist after Berra's BE-08/09/10 are merged.
   **Until then the student and officer pages fail with `NoReverseMatch`** (the new menu item and tab need those names).
   To work before that, use the optional folder `PREVIEW_ONLY/` (see its README).
4. `python manage.py check`, then log in with the three demo accounts and walk the screens in "Manual check".

## Contract with the backend (taken from `04_Frontend_Reference`; no name was added)

URL names and arguments:

| Name | Arguments | Method | Fields posted |
|---|---|---|---|
| `my_registrations` | - | GET | - |
| `event_register` | event id | POST | optional `next=registrations` |
| `registration_cancel` | registration id | POST | optional `next=registrations` |
| `manage_registrations` | club id, event id | GET | - |
| `manage_registration_create` | club id, event id | POST (admin) | `user_id` |
| `manage_registration_update` | club id, event id, registration id | POST | `status` = `confirmed` or `cancelled` |
| `manage_registration_delete` | club id, event id, registration id | POST (admin) | - |
| `manage_announcements` | club id | GET | - |
| `manage_announcement_create` | club id | GET, POST | form fields |
| `manage_announcement_edit` | club id, announcement id | GET, POST | form fields |
| `manage_announcement_delete` | club id, announcement id | POST | - |

Context used by each template:

| Template | Variables |
|---|---|
| `student/event_detail.html` | `event` (title, club_name, club_id, start_at, end_at, capacity, places_left, confirmed_count, **confirmed, cancelled, attended**, **can_register, can_cancel**, has_started), `registration` (pk, status, optional `attended`) |
| `partials/ticket.html` (event list) | `event.own_registration` (pk, status). **Optional:** `event.can_register`, `event.can_cancel`; without them the list shows only the status badge and the buttons stay on the event page |
| `student/registrations.html` | `registrations`: each row has pk, status, attended, event (title, start_at, club.name, club.status), event_id, `student_can_cancel`, `can_confirm` |
| `manage/registrations.html` | `club`, `event` (title, start_at, capacity, places_left, confirmed, cancelled, attended), `registrations` (pk, user.name, user.email, status, attended, registered_at, `can_cancel`, `can_confirm`, `can_delete`), `students` (pk, name, email; admin only) |
| `manage/announcements.html`, `student/club_detail.html` | `announcements`: each item has pk, title, content, author_name, published_at |
| `manage/announcement_form.html` | `club`, `form` (a Django form; every field is drawn with its label and errors, so the field names do not matter), `is_new` |

Rules the screens rely on (backend must enforce them; hiding a button is not security): capacity and the last place,
no registration for events that started, cancelled registrations do not use a place, officers only for assigned clubs,
admin-only create and delete of a registration, author taken from the session.

## Please confirm with Berra

- `next=registrations` is optional. If the backend ignores it, the user lands on the event page after Cancel / Register again.
- `registration.attended`, `event.can_register`, `event.can_cancel` and `event.has_started` should exist on the event page
  (`has_started` already comes from `decorate_event`). A missing flag only hides a message; it never raises an error.
- Messages the screens expect from the backend (shown in the green and red banner): registered, cancelled, event full,
  already registered, registration closed. The wording is free.

## Test evidence

Run on PostgreSQL 16 with the Week 2 `schema.sql` and `seed.sql` (210 rows) and a stand-in backend that follows the contract:
`PREVIEW_ONLY/tests/e2e_week3.py` = **145 checks, 0 failed**. It covers: every page for the three roles; register,
cancel, register again; full event and the last place with two students; past event; another student's registration;
officer of another club; admin create and delete; announcement create, edit, delete, empty form errors, HTML escaping,
author from the session; CSRF on every new POST; every new form is POST and `data-once`.
The Week 2 `verify_sprint1` suite also passes (13 of 14); the one failure is `test_week2_navigation_and_scope`, which
still expects `/registrations/` to be a 404 and has to be updated when the real registration URL is added.
Screens were also checked in a browser at 1100 px and 390 px width.

## Manual check (three roles)

Student: Events -> Register (message, badge, places left -1) -> Cancel (confirm box) -> Register again -> My registrations;
a full event shows "This event is full." and no button; a past event shows "registration is closed".
Officer: Manage events -> club -> Events -> Registrations (counters, Cancel / Confirm again, no Delete); Announcements tab ->
Create / Edit / Delete; a student sees the announcement on the club page.
Admin: the same, plus "Add a registration" and Delete; Announcements of any club.

## Effect on the report (Section 4)

The student menu now has five items (Clubs, My registrations, My memberships, Events, Profile) and the club page has four
tabs (Details, Members, Events, Announcements). Update the text and Figure 13 when the new screenshots are made.
