"""Run from the project directory: python tests/test_preview.py.
Tests only the existing preview URL/template contract, not the real backend or DB.
"""
from html.parser import HTMLParser
from pathlib import Path
import os
import sys
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "preview"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "preview_site.settings")
import django
django.setup()
from django.test import Client
from django.conf import settings
from preview_site import sample_data as d

settings.ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = set()
        self.forms = []
        self.form = None
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href", "").startswith("/"):
            self.links.add(a["href"])
        elif tag == "form":
            self.form = {"action": a.get("action"), "method": a.get("method", "get"), "csrf": False}
            self.forms.append(self.form)
        elif tag == "input" and self.form is not None and a.get("name") == "csrfmiddlewaretoken":
            self.form["csrf"] = True
    def handle_endtag(self, tag):
        if tag == "form":
            self.form = None

roles = {
    "student": ["/clubs/", "/events/", "/memberships/", "/registrations/", "/attendance/"],
    "officer": ["/manage/clubs/", "/manage/clubs/1/events/", "/reports/memberships/"],
    "admin": ["/admin/users/", "/admin/categories/", "/admin/clubs/", "/admin/memberships/", "/reports/memberships/"],
}
view_count = form_count = 0
for role, paths in roles.items():
    client = Client(enforce_csrf_checks=True)
    assert client.get("/login/").status_code == 200
    token = client.cookies["csrftoken"].value
    r = client.post("/login/", {"email": role + "@example.edu", "password": "test-only", "csrfmiddlewaretoken": token})
    assert r.status_code == 302
    pending = set(paths + ["/profile/", "/clubs/", "/events/", "/announcements/"])
    seen = set()
    forms = set()
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        res = client.get(path)
        assert res.status_code == 200, (role, path, res.status_code)
        html = res.content.decode()
        page = Page(html)
        pending.update(page.links - seen)
        for f in page.forms:
            if f["method"].lower() == "post":
                assert f["csrf"], (role, path, f)
                assert f["action"], (role, path, f)
                forms.add((path, f["action"]))
        view_count += 1
    for source, action in sorted(forms):
        if action == "/logout/":
            continue
        res = client.post(action, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
                          HTTP_REFERER="http://testserver" + source)
        assert res.status_code == 302, (role, action, res.status_code)
        # A successful preview submission is deliberately not durable.
        form_count += 1
    assert client.get("/clubs/999/").status_code == 404
    if role == "student":
        assert client.get("/admin/users/").status_code == 403
        assert client.get("/reports/memberships/").status_code == 403
        assert 'Event is full' in client.get("/events/2/").content.decode()
        assert 'Apply for membership' in client.get("/clubs/3/").content.decode()
        assert 'Withdraw application' in client.get("/clubs/2/").content.decode()
        assert 'Register again' in client.get("/events/3/").content.decode()
    if role == "officer":
        assert client.get("/memberships/").status_code == 403
        assert client.get("/manage/clubs/2/").status_code == 403
        assert client.get("/admin/users/").status_code == 403
        assert client.get("/manage/clubs/1/events/2/edit/").status_code == 404
        assert b"Photo Basics" not in client.get("/reports/attendance/").content
        assert b"Zeynep Sahin" not in client.get("/reports/participation/").content
    if role == "admin":
        assert b'name="status"' in client.get("/admin/memberships/").content
        assert b'N/A' in client.get("/reports/attendance/").content
        assert b'No attendance' in client.get("/reports/participation/?from=2000-01-01&to=2000-01-02").content
        assert b'Choose a valid date range' in client.get("/reports/participation/?from=2020-01-02&to=2020-01-01").content
        assert b'No clubs to report' in client.get("/reports/memberships/?category=999").content
        assert b'Intro to Python Meetup' not in client.get("/reports/places/").content
    assert b'current_password' not in client.get("/profile/").content
    assert client.post("/profile/", {}).status_code == 403
    assert client.get("/logout/").status_code == 405
    assert client.post("/logout/", {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}).status_code == 302
    assert client.get("/profile/").status_code == 302
    print(f"PASS {role}: {len(seen)} unique pages, {len(forms)} POST forms incl. logout")

# Check the schema-like demo rows, not PostgreSQL.
for event in d.EVENTS:
    regs = [r for r in d.REGISTRATIONS if r["event_id"] == event["event_id"]]
    assert event["confirmed_count"] == sum(r["status"] == "confirmed" for r in regs)
    assert event["cancelled_count"] == sum(r["status"] == "cancelled" for r in regs)
    assert event["attended_count"] == sum(r["has_attendance"] for r in regs if r["status"] == "confirmed")
    assert event["places_left"] == event["capacity"] - event["confirmed_count"] >= 0
assert len({(r["user_id"],r["event_id"]) for r in d.REGISTRATIONS}) == len(d.REGISTRATIONS)
print(f"PASS: {view_count} role/page combinations and {form_count} non-logout POST submissions; role, CSRF, 404, reports and count checks.")
