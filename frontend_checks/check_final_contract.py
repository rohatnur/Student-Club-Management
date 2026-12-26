"""Final UI contract smoke tests using Berra's actual Django URLs/forms/templates.
Run from merged project root: python frontend_checks/check_final_contract.py
No PostgreSQL queries are made; report and event rows are explicit fixtures.
Optionally set UI_FIXTURES_DIR to export HTML for browser-only visual checks.
"""
import datetime as dt
import os
from decimal import Decimal
from pathlib import Path
import sys
from types import SimpleNamespace as N
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
# Only for local frontend testing. No real credentials are created or read by this script.
os.environ.setdefault("SECRET_KEY", "frontend-template-test-only-" * 3)
os.environ.setdefault("DB_NAME", "frontend_fixture_no_database")
os.environ.setdefault("DB_USER", "frontend_fixture_no_database")

import django
django.setup()
from django.contrib.messages import constants, Message
from django.template.loader import get_template, render_to_string
from django.urls import resolve, reverse
from clubs.forms import EventForm, ReportFilterForm
from clubs.models import Club

NOW = dt.datetime(2026, 12, 27, 14, 0)
club = N(pk=1, club_id=1, name="Chess Club", status="active", category_name="Games")
details = {"location": "Lab B-204", "tags": ["workshop", "team & play"],
           "requirements": "Bring a laptop."}
event = N(pk=2, event_id=2, club_id=1, club_name=club.name, title="Open Night",
          capacity=10, confirmed_count=3, confirmed=3, cancelled=1, attended=2, places_left=7,
          has_started=False, can_register=True, can_cancel=False, start_at=NOW,
          end_at=NOW + dt.timedelta(hours=2), details=details,
          location=details["location"], tags=", ".join(details["tags"]),
          requirements=details["requirements"], own_registration=None)

def render(template, role="officer", page="reports", **ctx):
    return render_to_string(template, {
        "current_user": N(name="Fixture User", role=role),
        "request": N(resolver_match=N(url_name=page)),
        "csrf_token": "T" * 64, "club": club, "event": event, **ctx
    })

def report_data(raw=False):
    f = ReportFilterForm({"start_date": "2026-09-01", "end_date": "2027-01-31"})
    f.fields["category_id"].queryset = f.fields["category_id"].queryset.none()
    assert f.is_valid()
    base = dict(club_name=club.name, title=event.title, start_at=NOW, confirmed=3)
    r = dict(filter_form=f, reports_valid=True,
             r01=[dict(club=club.name, category_name="Games", members=0)],
             r02=[dict(base, capacity=10, places_left=7)],
             r03=[dict(name="Fixture Student", attended_events=0)],
             r04=[dict(club=club.name, event_count=0)],
             r05=[dict(base, attended=2, attendance_rate=Decimal("66.67")),
                  dict(base, title="No registrations", confirmed=0, attended=0, attendance_rate=None),
                  dict(base, title="No attendance", attended=0, attendance_rate=Decimal("0"))])
    if raw:
        for name, mapping in {
            "r01": {"category_name": "category", "members": "approved_members"},
            "r02": {"club_name": "club"},
            "r03": {"attended_events": "attended"},
            "r04": {"event_count": "total_events"},
        }.items():
            for row in r[name]:
                for key, new in mapping.items():
                    row[new] = row.pop(key)
    return r

class FinalFrontendTests(unittest.TestCase):
    def test_all_templates_compile(self):
        for path in (ROOT / "templates").rglob("*.html"):
            with self.subTest(template=path.name):
                get_template(path.relative_to(ROOT / "templates").as_posix())

    def test_reports_both_column_contracts(self):
        # Output values (including zeros) must agree across the current backend
        # aliases and final SQL names. Scope and grouping are backend responsibilities.
        original = render("manage/reports.html", **report_data())
        for raw in (False, True):
            html = render("manage/reports.html", **report_data(raw))
            self.assertEqual(html, original)
            for text in ("R01:", "R02:", "R03:", "R04:", "R05:", "Games",
                         'data-label="Approved members">0</td>',
                         'data-label="Attended events">0</td>',
                         'data-label="Events">0</td>',
                         'data-label="Places left">7</td>',
                         "66.67%", "N/A", "0.00%"):
                self.assertIn(text, html)

    def test_jsonb_detail_form_and_tag_url(self):
        html = render("student/event_detail.html", role="student", page="event_detail", registration=None)
        for text in ("Lab B-204", "Bring a laptop.", "?tag=workshop", "?tag=team%20%26%20play"):
            self.assertIn(text, html)
        listing = render("student/event_list.html", role="student", page="event_list", events=[event], tag="workshop")
        self.assertIn("Lab B-204", listing)
        self.assertIn("Show all events", listing)
        form = render("manage/event_form.html", page="manage_event_edit", is_new=False, errors={})
        for text in ('name="capacity"', 'min="3"', 'name="location"', 'maxlength="150"',
                     'name="tags"', 'value="workshop, team &amp; play"', 'name="requirements"',
                     'value="Bring a laptop."', 'maxlength="300"'):
            self.assertIn(text, form)
        # Verify the exact fields are accepted by Berra's real form.
        data = dict(club="1", title=event.title, start_at="2026-12-27T14:00",
                    end_at="2026-12-27T16:00", capacity="10",
                    location="Lab B-204", tags="Workshop, workshop, Team & Play",
                    requirements="Bring a laptop.")
        f = EventForm(data)
        with patch.object(f.fields["club"], "clean", return_value=Club(club_id=1)):
            self.assertTrue(f.is_valid(), f.errors)
        self.assertEqual(f.cleaned_data["details"], details)

    def test_trigger_messages_and_retained_values(self):
        # These are message fixtures matching the given DB rules, not a trigger test.
        full = Message(constants.ERROR, "Event is full.")
        html = render("student/event_list.html", role="student", page="event_list",
                      events=[], messages=[full])
        self.assertIn('role="alert">Event is full.</p>', html)
        html = render("manage/event_form.html", page="manage_event_edit", is_new=False,
                      errors={"form": "Capacity cannot be lower than confirmed registrations.",
                              "capacity": "Capacity must be at least 3."})
        self.assertIn('role="alert">Capacity cannot be lower than confirmed registrations.', html)
        self.assertIn("Capacity must be at least 3.", html)
        self.assertIn('name="location" value="Lab B-204"', html)
        self.assertIn('name="capacity" type="number" min="3"', html)
        self.assertIn('name="csrfmiddlewaretoken"', html)

    def test_roles_and_registration_routes(self):
        for role in ("student", "officer", "admin"):
            html = render("base.html", role=role)
            self.assertEqual('href="/reports/"' in html, role != "student")
        self.assertEqual(resolve(reverse("event_register", args=[2])).url_name, "event_register")
        self.assertEqual(resolve(reverse("registration_cancel", args=[5])).url_name, "registration_cancel")

def export_fixtures(path):
    path.mkdir(parents=True, exist_ok=True)
    low_capacity_event = N(**{**vars(event), "capacity": 2})
    full_event = N(**{**vars(event), "confirmed": 10, "confirmed_count": 10, "attended": 0, "places_left": 0, "can_register": False})
    for filename, html in {
        "reports.html": render("manage/reports.html", **report_data(raw=True)),
        "event_form_error.html": render("manage/event_form.html", page="manage_event_edit", is_new=False, event=low_capacity_event,
            errors={"form": "Capacity cannot be lower than confirmed registrations."}),
        "event_detail.html": render("student/event_detail.html", role="student", page="event_detail", registration=None, event=full_event,
            messages=[Message(constants.ERROR, "Event is full.")]),
    }.items():
        (path / filename).write_text(html, encoding="utf-8")

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(FinalFrontendTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful() and os.getenv("UI_FIXTURES_DIR"):
        export_fixtures(Path(os.environ["UI_FIXTURES_DIR"]))
    sys.exit(not result.wasSuccessful())
