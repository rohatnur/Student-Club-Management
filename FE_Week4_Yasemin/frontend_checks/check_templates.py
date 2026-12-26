"""Week 4 sablonlarini GECICI (sahte) veriyle render edip kontrol eder.
Gercek backend/PostgreSQL testi DEGILDIR. base.html, badge.html ve seats.html (Week 2 dosyalari)
burada yalnizca test icin taklit edilir.
Calistirma:  pip install django  &&  python check_templates.py
"""
import datetime as dt, pathlib, re, unittest
from decimal import Decimal
from html.parser import HTMLParser
from types import SimpleNamespace as N

import django
from django.conf import settings

TEMPLATES = pathlib.Path(__file__).resolve().parent.parent / "03_Source_Code" / "templates"
STUBS = {
    "base.html": '{% include "partials/navigation.html" %}{% block content %}{% endblock %}',
    "partials/seats.html": "",
    "partials/badge.html": "<span>{{ value }}</span>",
}
settings.configure(
    ROOT_URLCONF=__name__, USE_TZ=True, TIME_ZONE="Europe/Istanbul",
    TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates", "OPTIONS": {"loaders": [
        ("django.template.loaders.filesystem.Loader", [str(TEMPLATES)]),
        ("django.template.loaders.locmem.Loader", STUBS)]}}],
)
django.setup()
from django import forms
from django.template.loader import render_to_string
from django.urls import path

def v(*a, **k): pass
E = "manage/clubs/<int:club_id>/events/<int:event_id>/"
urlpatterns = [path(p, v, name=n) for n, p in [
    ("my_attendance", "attendance/"), ("reports", "reports/"),
    ("manage_attendance", E + "attendance/"),
    ("manage_attendance_create", E + "attendance/<int:registration_id>/new/"),
    ("manage_attendance_update", E + "attendance/<int:registration_id>/edit/"),
    ("manage_attendance_delete", E + "attendance/<int:registration_id>/delete/"),
    ("manage_registrations", E + "registrations/"),
    ("manage_registration_create", E + "registrations/new/"),
    ("manage_registration_update", E + "registrations/<int:registration_id>/edit/"),
    ("manage_registration_delete", E + "registrations/<int:registration_id>/delete/"),
    ("manage_events", "manage/clubs/<int:club_id>/events/"),
    ("manage_club_edit", "manage/clubs/<int:club_id>/"), ("manage_members", "manage/clubs/<int:club_id>/members/"),
    ("manage_announcements", "manage/clubs/<int:club_id>/announcements/"),
    ("manage_announcement_create", "manage/clubs/<int:club_id>/announcements/new/"),
    ("manage_announcement_edit", "manage/clubs/<int:club_id>/announcements/<int:pk>/edit/"),
    ("manage_announcement_delete", "manage/clubs/<int:club_id>/announcements/<int:pk>/delete/"),
    ("manage_event_create", "manage/clubs/<int:club_id>/events/new/"),
    ("manage_event_edit", "manage/clubs/<int:club_id>/events/<int:pk>/edit/"),
    ("manage_event_delete", "manage/clubs/<int:club_id>/events/<int:pk>/delete/"),
    ("event_detail", "events/<int:pk>/"), ("club_detail", "clubs/<int:pk>/"),
    ("event_register", "events/<int:pk>/register/"), ("registration_cancel", "registrations/<int:pk>/cancel/"),
    ("membership_apply", "clubs/<int:pk>/apply/"), ("membership_withdraw", "memberships/<int:pk>/withdraw/"),
    *[(n, n + "/") for n in ("user_list category_list admin_club_list membership_list manage_event_index "
        "my_clubs club_list my_registrations my_memberships event_list profile").split()]]]

UTC = dt.timezone.utc
START = dt.datetime(2026, 11, 10, 11, 0, tzinfo=UTC)   # Istanbul 14:00
END = START + dt.timedelta(hours=2)
club = N(pk=1, club_id=1, name="Chess", status="active", category_name="Games", description="d")
event = N(pk=2, event_id=2, club_id=1, club_name="Chess", capacity=10, has_started=False, can_register=True, can_cancel=False, title="<b>Open</b> Night", start_at=START, end_at=END, club=club,
          confirmed=3, cancelled=1, attended=1, places_left=7)

def reg(pk, status="confirmed", attended=False, can_mark=True):
    return N(pk=pk, user=N(name=f"Student{pk}", email=f"s{pk}@x.edu"), status=status,
             attended=attended, can_mark=can_mark, attendance_input="2026-11-10T14:00:00",
             attendance=N(attended_at=START) if attended else None, event=event,
             registered_at=START, can_cancel=False, can_confirm=False, can_delete=False)

def render(name, role="officer", page="", **ctx):
    ctx = {"current_user": N(role=role), "csrf_token": "T" * 64, "club": club, "event": event,
           "request": N(resolver_match=N(url_name=page)), **ctx}
    return render_to_string(name, ctx)

class Forms(HTMLParser):
    def __init__(self, html):
        super().__init__(); self.forms, self.stack, self.bad = [], [], []
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form": self.forms.append(dict(a, fields={}))
        if tag == "input" and self.forms: self.forms[-1]["fields"][a.get("name")] = a
        if tag not in ("input", "br", "meta", "link", "img"): self.stack.append(tag)
    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag: self.bad.append(tag)

class FilterForm(forms.Form):
    start_date = forms.DateField()
    end_date = forms.DateField()
    def clean(self):
        d = super().clean()
        if d.get("start_date") and d.get("end_date") and d["start_date"] > d["end_date"]:
            raise forms.ValidationError("Start date is after end date.")
        return d

def report_ctx(valid=True, empty=False, data=None):
    base = dict(filter_form=FilterForm(data), reports_valid=valid)
    if empty or not valid:
        return dict(base, r01=[], r02=[], r03=[], r04=[], r05=[])
    ev = dict(club_name="Chess", title="Night", start_at=START, confirmed=3)
    return dict(base, r01=[dict(club="Chess", category_name="Games", members=0)],
        r02=[dict(ev, capacity=10, places_left=7)], r03=[dict(name="Ada", attended_events=0)],
        r04=[dict(club="Chess", event_count=0)],
        r05=[dict(ev, attended=2, attendance_rate=Decimal("66.6666666666666667")),
             dict(ev, attended=0, confirmed=0, attendance_rate=None),
             dict(ev, attended=0, attendance_rate=Decimal("0"))])

BASE = "/manage/clubs/1/events/2/attendance/"

class AttendanceTests(unittest.TestCase):
    def page(self, rows, finished=True):
        html = render("manage/attendance.html", registrations=rows, event_finished=finished)
        p = Forms(html); self.assertEqual((p.bad, p.stack), ([], []))
        for f in p.forms:
            self.assertEqual(f["method"], "post"); self.assertIn("csrfmiddlewaretoken", f["fields"])
        return html, p.forms

    def test_not_marked_only_create(self):
        _, f = self.page([reg(5)])
        self.assertEqual([x["action"] for x in f], [BASE + "5/new/"])
        i = f[0]["fields"]["attended_at"]
        self.assertEqual((i["min"], i["value"], i["max"]),
                         ("2026-11-10T14:00:00", "2026-11-10T14:00:00", "2026-11-10T16:00:00"))

    def test_attended_has_edit_and_remove(self):
        html, f = self.page([reg(5, attended=True)])
        self.assertEqual([x["action"] for x in f], [BASE + "5/edit/", BASE + "5/delete/"])
        self.assertIn("Attended: 10 Nov 2026, 14:00", html)

    def test_cancelled_has_no_button(self):
        html, f = self.page([reg(5, "cancelled", can_mark=False)])
        self.assertEqual(f, []); self.assertIn("cancelled", html)

    def test_unfinished_event(self):
        html, f = self.page([reg(5, can_mark=False)], finished=False)
        self.assertEqual(f, []); self.assertIn("after the event ends", html)

    def test_empty_and_escaping(self):
        html, _ = self.page([])
        self.assertIn("No registrations yet.", html); self.assertNotIn("<b>Open</b>", html)

class StudentTests(unittest.TestCase):
    def test_history(self):
        html = render("student/attendance.html", role="student",
                      registrations=[reg(1, attended=True), reg(2)])
        self.assertIn("Attended: 10 Nov 2026, 14:00", html); self.assertIn("Not marked", html)
        self.assertNotIn("<form", html)
        self.assertIn("No completed registrations.", render("student/attendance.html", role="student", registrations=[]))

class ReportTests(unittest.TestCase):
    def test_values(self):
        html = render("manage/reports.html", **report_ctx())
        for text in ("R01", "R02", "R03", "R04", "R05", "66.67%", "N/A", "0.00%", "10 Nov 2026, 14:00"):
            self.assertIn(text, html)
        for table in re.findall(r"<table.*?</table>", html, re.S):
            n = table.count("<th ")
            for row in re.findall(r"<tbody>.*?</tbody>", table, re.S)[0].split("</tr>")[:-1]:
                self.assertEqual(row.count("<td "), n)
        p = Forms(html); self.assertEqual((p.bad, p.stack), ([], []))
        self.assertEqual(p.forms[0]["method"], "get"); self.assertIn('name="start_date"', html)

    def test_empty(self):
        html = render("manage/reports.html", **report_ctx(empty=True))
        self.assertEqual(html.count("No results."), 5); self.assertNotIn("<table", html)

    def test_invalid_filter(self):
        data = {"start_date": "2027-02-01", "end_date": "2026-09-01"}
        html = render("manage/reports.html", **report_ctx(valid=False, data=data))
        self.assertIn("Start date is after end date.", html)
        self.assertIn('role="alert"', html); self.assertNotIn("<table", html)

class NavigationAndRegistrationTests(unittest.TestCase):
    def nav(self, role, page=""):
        return render("partials/navigation.html", role=role, page=page)

    def test_links_by_role(self):
        for role, has, lacks in [("student", "/attendance/", "/reports/"),
                                 ("officer", "/reports/", "/attendance/"),
                                 ("admin", "/reports/", "/attendance/")]:
            html = self.nav(role)
            self.assertIn(f'href="{has}"', html); self.assertNotIn(f'href="{lacks}"', html)
        self.assertNotIn("/reports/", self.nav(""))

    def test_current_page(self):
        for role, page, label in [("student", "my_attendance", "My attendance"),
                ("officer", "reports", "Reports"), ("officer", "manage_attendance", "Manage events"),
                ("admin", "manage_attendance", "Events")]:
            html = self.nav(role, page)
            self.assertEqual(html.count('aria-current="page"'), 1, (role, page))
            self.assertRegex(html, rf'aria-current="page">{label}</a>')

    def test_registrations_link(self):
        html = render("manage/registrations.html", registrations=[reg(1)], students=[])
        self.assertIn(f'href="{BASE}"', html)

class Week3RegressionTests(unittest.TestCase):
    """Week 3 ekranlari Week 4 degisikliklerinden sonra da render ediliyor mu."""
    def test_week3_pages(self):
        item = N(pk=1, title="News", content="x", author_name="A", published_at=START)
        row = reg(1); row.event_id = 2; row.student_can_cancel = True
        for name, role, ctx in [
                ("manage/registrations.html", "admin", dict(registrations=[reg(1)], students=[])),
                ("manage/announcements.html", "officer", dict(announcements=[item])),
                ("manage/announcement_form.html", "officer", dict(form=FilterForm(), is_new=True)),
                ("manage/events.html", "officer", dict(events=[event])),
                ("student/registrations.html", "student", dict(registrations=[row])),
                ("student/event_list.html", "student", dict(events=[event])),
                ("student/event_detail.html", "student", dict(registration=None)),
                ("student/club_detail.html", "student", dict(announcements=[item], membership=None))]:
            html = render(name, role=role, **ctx)
            p = Forms(html); self.assertEqual((p.bad, p.stack), ([], []), name)
            for f in p.forms:
                self.assertIn("csrfmiddlewaretoken", f["fields"], name)

    def test_counters_and_tabs_kept(self):
        html = render("manage/registrations.html", page="manage_attendance", registrations=[reg(1)], students=[])
        self.assertEqual(html.count('class="counter"'), 4)
        self.assertRegex(html, r'events/" aria-current="page">Events</a>')

if __name__ == "__main__":
    unittest.main(verbosity=2)
