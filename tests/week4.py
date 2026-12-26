"""Week 4 attendance, reporting and access tests (real PostgreSQL)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from decimal import Decimal
from threading import Barrier
import unittest

from django.db import connection, connections
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from clubs.models import Attendance, Category, Club, Event, EventRegistration, Membership, User
from clubs.reports import build_reports
from tests.integration import ScreenTests, HASH, PASSWORD


# Rohat's report_queries.sql, unchanged logic; only dates are parameterized.
REPORT_SQL = {
    "r01": """SELECT c.club_id, c.name AS club, ca.name AS category,
       COUNT(m.membership_id) AS approved_members
FROM clubs c
JOIN categories ca ON c.category_id = ca.category_id
LEFT JOIN memberships m ON c.club_id = m.club_id
    AND m.status = 'approved'
GROUP BY c.club_id, c.name, ca.name
ORDER BY c.club_id""",
    "r02": """SELECT e.event_id, c.name AS club, e.title,
       e.capacity - COUNT(r.registration_id) AS places_left
FROM events e
JOIN clubs c ON e.club_id = c.club_id
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
WHERE e.start_at > CURRENT_TIMESTAMP AND c.status = 'active'
GROUP BY e.event_id, c.name, e.title, e.capacity
ORDER BY e.event_id""",
    "r03": """SELECT u.user_id, u.name, COUNT(a.attendance_id) AS attended
FROM users u
JOIN event_registrations r ON u.user_id = r.user_id
JOIN events e ON r.event_id = e.event_id
LEFT JOIN attendance a ON r.registration_id = a.registration_id
WHERE u.role = 'student' AND r.status = 'confirmed'
    AND e.start_at >= %s
    AND e.start_at < %s
GROUP BY u.user_id, u.name
ORDER BY u.user_id""",
    "r04": """SELECT c.club_id, c.name AS club, COUNT(e.event_id) AS total_events
FROM clubs c
LEFT JOIN events e ON c.club_id = e.club_id
    AND e.start_at >= %s
    AND e.start_at < %s
GROUP BY c.club_id, c.name
ORDER BY total_events DESC, c.club_id""",
    "r05": """SELECT e.event_id, e.title,
       ROUND(100.0 * COUNT(a.attendance_id) /
       NULLIF(COUNT(r.registration_id), 0), 2) AS attendance_rate
FROM events e
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
LEFT JOIN attendance a ON r.registration_id = a.registration_id
GROUP BY e.event_id, e.title
ORDER BY e.event_id""",
}

REPORT_FIELDS = {
    "r01": ('club_id', 'club', 'category_name', 'members'),
    "r02": ('event_id', 'club_name', 'title', 'places_left'),
    "r03": ('user_id', 'name', 'attended_events'),
    "r04": ('club_id', 'club', 'event_count'),
    "r05": ('event_id', 'title', 'attendance_rate'),
}


class Week4Tests(ScreenTests):
    def compare_sql_report(self, key, reports, params=()):
        """Compare the actual ORM values and order with Rohat's PostgreSQL SQL."""
        with connection.cursor() as cursor:
            cursor.execute(REPORT_SQL[key], params)
            expected = cursor.fetchall()
        actual = [tuple(row[field] for field in REPORT_FIELDS[key]) for row in reports[key]]
        self.assertEqual(actual, expected, key)

    def completed(self, user=None, club=None, status="confirmed"):
        event = self.make_event(club or self.club, past=True)
        row = EventRegistration.objects.create(event=event, user=user or self.student, status=status)
        return event, row

    def args(self, event, row):
        return [event.club_id, event.pk, row.pk]

    def attendance_data(self, when):
        return {"attended_at": when.strftime("%Y-%m-%dT%H:%M:%S")}

    def period(self):
        today = timezone.now().date()
        return today - timedelta(days=5), today + timedelta(days=5)

    def test_week4_attendance_crud_and_duplicate(self):
        event, row = self.completed()
        args = self.args(event, row)
        mark = event.start_at + timedelta(minutes=15)
        self.login(self.officer)
        self.contains(self.post("manage_attendance_create", args, self.attendance_data(mark), follow=True),
                      "Attendance recorded.")
        record = Attendance.objects.get(registration=row)
        self.assertEqual(record.attended_at, mark.replace(microsecond=0))
        self.contains(self.post("manage_attendance_create", args, self.attendance_data(mark), follow=True),
                      "Attendance is already recorded")
        self.assertEqual(Attendance.objects.filter(registration=row).count(), 1)
        later = mark + timedelta(minutes=15)
        self.contains(self.post("manage_attendance_update", args, self.attendance_data(later), follow=True),
                      "Attendance updated.")
        record.refresh_from_db()
        self.assertEqual(record.attended_at, later.replace(microsecond=0))
        self.login(self.admin)
        self.contains(self.post("manage_attendance_delete", args, follow=True), "Attendance removed.")
        self.assertFalse(Attendance.objects.filter(registration=row).exists())
        row.refresh_from_db()
        self.assertEqual(row.status, "confirmed")
        self.contains(self.post("manage_attendance_update", args, self.attendance_data(mark), follow=True),
                      "No attendance record to edit")

    def test_week4_attendance_validation(self):
        ended, cancelled = self.completed(status="cancelled")
        future = EventRegistration.objects.create(event=self.event, user=self.student)
        event, confirmed = self.completed(user=self.other)
        self.login(self.admin)
        self.contains(self.post("manage_attendance_create", self.args(ended, cancelled),
                                self.attendance_data(ended.start_at + timedelta(minutes=10)), follow=True),
                      "Only confirmed registrations")
        self.contains(self.post("manage_attendance_create", self.args(self.event, future),
                                self.attendance_data(self.event.start_at + timedelta(minutes=10)), follow=True),
                      "after the event ends")
        for when in (event.start_at - timedelta(minutes=5), event.end_at + timedelta(minutes=5)):
            self.contains(self.post("manage_attendance_create", self.args(event, confirmed),
                                    self.attendance_data(when), follow=True), "within the event")
        self.contains(self.post("manage_attendance_create", self.args(event, confirmed),
                                {"attended_at": "invalid"}, follow=True), "Enter a valid date/time")
        self.assertFalse(Attendance.objects.exists())

    def test_week4_attendance_scope_and_student_history(self):
        event, row = self.completed()
        other_event, other_row = self.completed(user=self.other, club=self.outside)
        event.title = "Own completed event"
        event.save(update_fields=["title"])
        other_event.title = "Outside private event"
        other_event.save(update_fields=["title"])
        Attendance.objects.create(registration=row, attended_at=event.start_at)
        Attendance.objects.create(registration=other_row, attended_at=other_event.start_at)
        self.login(self.student)
        history = self.get("my_attendance")
        self.contains(history, event.title)
        self.assertNotIn(other_event.title, history.content.decode())
        self.assertEqual(self.get("manage_attendance", [self.club.pk, event.pk]).status_code, 403)
        self.assertEqual(self.get("reports").status_code, 403)
        self.assertEqual(self.post("manage_attendance_delete", self.args(event, row)).status_code, 403)
        self.login(self.officer)
        self.assertEqual(self.get("my_attendance").status_code, 403)
        self.assertEqual(self.get("manage_attendance", [self.outside.pk, other_event.pk]).status_code, 404)
        self.assertEqual(self.post("manage_attendance_delete", self.args(other_event, other_row)).status_code, 404)
        self.assertEqual(self.post("manage_attendance_delete", [self.club.pk, event.pk, other_row.pk]).status_code, 404)
        self.assertTrue(Attendance.objects.filter(registration=other_row).exists())
        self.login(self.admin)
        self.ok(self.get("manage_attendance", [self.outside.pk, other_event.pk]))

    def test_week4_attendance_protects_registration_and_event(self):
        event, row = self.completed()
        mark = event.start_at + timedelta(minutes=10)
        Attendance.objects.create(registration=row, attended_at=mark)
        self.login(self.admin)
        args = self.args(event, row)
        self.contains(self.post("manage_registration_update", args, {"status": "cancelled"}, follow=True),
                      "with attendance cannot")
        self.contains(self.post("manage_registration_delete", args, follow=True), "with attendance cannot")
        start = event.start_at + timedelta(minutes=30)
        form = {"title": event.title, "start_at": start.strftime("%Y-%m-%dT%H:%M"),
                "end_at": event.end_at.strftime("%Y-%m-%dT%H:%M"), "capacity": 3}
        self.contains(self.post("manage_event_edit", [self.club.pk, event.pk], form),
                      "Event dates cannot exclude existing attendance")
        event.refresh_from_db()
        self.assertLess(event.start_at, mark)
        row.refresh_from_db()
        self.assertEqual(row.status, "confirmed")
        self.assertTrue(Attendance.objects.filter(registration=row).exists())

    def test_week4_r01_r02_members_and_places(self):
        Membership.objects.create(club=self.club, user=self.student, status="approved")
        Membership.objects.create(club=self.club, user=self.other, status="pending")
        extra_category = Category.objects.create(name="Arts")
        empty = Club.objects.create(name="Empty club", category=extra_category)
        EventRegistration.objects.create(event=self.event, user=self.student, status="confirmed")
        EventRegistration.objects.create(event=self.event, user=self.other, status="cancelled")
        past, _ = self.completed()
        start, end = self.period()
        data = build_reports(self.admin, start, end)
        self.compare_sql_report("r01", data)
        self.compare_sql_report("r02", data)
        members = {r["club_id"]: r["members"] for r in data["r01"]}
        self.assertEqual(members[self.club.pk], 2)  # approved officer + student
        self.assertEqual(members[empty.pk], 0)
        places = {r["event_id"]: r["places_left"] for r in data["r02"]}
        self.assertEqual(places[self.event.pk], 1)
        self.assertNotIn(past.pk, places)
        filtered = build_reports(self.admin, start, end, extra_category)
        self.assertEqual([r["club_id"] for r in filtered["r01"]], [empty.pk])
        self.assertEqual(filtered["r02"], data["r02"])

    def test_week4_r03_r04_dates_and_zero_counts(self):
        today = timezone.now().date()
        day = today - timedelta(days=3)
        start_time = datetime.combine(day, time(0, 0))
        boundary = Event.objects.create(club=self.club, title="At boundary", start_at=start_time,
                                        end_at=start_time+timedelta(hours=1), capacity=3)
        included = EventRegistration.objects.create(event=boundary, user=self.student)
        Attendance.objects.create(registration=included, attended_at=start_time+timedelta(minutes=15))
        EventRegistration.objects.create(event=boundary, user=self.other)
        past = Event.objects.create(club=self.club, title="Before range", start_at=start_time-timedelta(days=1),
                                    end_at=start_time-timedelta(hours=23), capacity=3)
        outside = EventRegistration.objects.create(event=past, user=self.student)
        Attendance.objects.create(registration=outside, attended_at=past.start_at)
        stop = Event.objects.create(club=self.club, title="Next day", start_at=start_time+timedelta(days=1),
                                    end_at=start_time+timedelta(days=1,hours=1), capacity=3)
        next_row = EventRegistration.objects.create(event=stop, user=self.student)
        Attendance.objects.create(registration=next_row, attended_at=stop.start_at)
        no_registration = self.person("no-registration")
        cancelled_only = self.person("cancelled-only")
        EventRegistration.objects.create(event=boundary, user=cancelled_only, status="cancelled")
        outside_period = self.person("outside-period")
        EventRegistration.objects.create(event=past, user=outside_period)
        data = build_reports(self.admin, day, day)
        params = (start_time, start_time + timedelta(days=1))
        self.compare_sql_report("r03", data, params)
        self.compare_sql_report("r04", data, params)
        participation = {r["user_id"]: r["attended_events"] for r in data["r03"]}
        self.assertEqual(participation[self.student.pk], 1)
        self.assertEqual(participation[self.other.pk], 0)
        for user in (no_registration, cancelled_only, outside_period):
            self.assertNotIn(user.pk, participation)
        activities = {r["club_id"]: r["event_count"] for r in data["r04"]}
        self.assertEqual(activities[self.club.pk], 1)
        self.assertEqual(activities[self.outside.pk], 0)
        self.assertEqual(data["r04"][0]["club_id"], self.club.pk)

    def test_week4_r05_rate_and_null(self):
        event, attended = self.completed()
        event.capacity = 3
        event.save(update_fields=["capacity"])
        Attendance.objects.create(registration=attended, attended_at=event.start_at)
        EventRegistration.objects.create(event=event, user=self.other, status="confirmed")
        third = self.person("third")
        EventRegistration.objects.create(event=event, user=third, status="confirmed")
        fourth = self.person("fourth")
        EventRegistration.objects.create(event=event, user=fourth, status="cancelled")
        data = build_reports(self.admin, *self.period())
        self.compare_sql_report("r05", data)
        rates = {r["event_id"]: r for r in data["r05"]}
        self.assertEqual(rates[event.pk]["confirmed"], 3)
        self.assertEqual(rates[event.pk]["attended"], 1)
        self.assertEqual(rates[event.pk]["attendance_rate"].quantize(Decimal("0.01")), Decimal("33.33"))
        self.assertIsNone(rates[self.event.pk]["attendance_rate"])
        self.login(self.admin)
        response = self.get("reports")
        self.contains(response, "N/A")
        self.contains(response, "33.33%")

    def test_week4_reports_scope_and_filters(self):
        event, row = self.completed()
        other_event, other_row = self.completed(user=self.other, club=self.outside)
        Attendance.objects.create(registration=row, attended_at=event.start_at)
        Attendance.objects.create(registration=other_row, attended_at=other_event.start_at)
        shared = EventRegistration.objects.create(event=other_event, user=self.student)
        Attendance.objects.create(registration=shared, attended_at=other_event.start_at)
        data = build_reports(self.officer, *self.period())
        for key in ("r01", "r02", "r04", "r05"):
            self.assertTrue(all(r["club_id"] == self.club.pk for r in data[key]), key)
        self.assertEqual([r["user_id"] for r in data["r03"]], [self.student.pk])
        self.assertEqual(data["r03"][0]["attended_events"], 1)
        admin_reports = build_reports(self.admin, *self.period())
        self.assertEqual({r["user_id"]: r["attended_events"] for r in admin_reports["r03"]},
                         {self.student.pk: 2, self.other.pk: 1})
        self.login(self.officer)
        response = self.get("reports")
        self.contains(response, "R01")
        self.assertNotIn(self.outside.name, response.content.decode())
        self.login(self.admin)
        self.contains(self.get("reports"), self.outside.name)
        invalid = self.get("reports", data={"start_date": "2026-11-10", "end_date": "2026-11-01"})
        self.contains(invalid, "End date must not be earlier")
        self.login(self.student)
        self.assertEqual(self.get("reports").status_code, 403)

    def test_week4_post_and_csrf(self):
        event, row = self.completed()
        args = self.args(event, row)
        self.login(self.admin)
        self.assertEqual(self.get("manage_attendance_create", args).status_code, 405)
        self.assertEqual(self.get("manage_attendance_delete", args).status_code, 405)
        c = Client(enforce_csrf_checks=True)
        c.get("/login/")
        token = c.cookies["csrftoken"].value
        self.assertEqual(c.post("/login/", {"email": self.admin.email, "password": PASSWORD,
                                           "csrfmiddlewaretoken": token}).status_code, 302)
        self.assertEqual(c.post(reverse("manage_attendance_create", args=args),
                                self.attendance_data(event.start_at)).status_code, 403)
        self.assertFalse(Attendance.objects.filter(registration=row).exists())
        self.assertEqual(Client().get(reverse("reports")).status_code, 302)


class AttendanceRaceTest(unittest.TestCase):
    def test_concurrent_attendance_and_cancel(self):
        category = Category.objects.create(name="Week 4 race")
        club = Club.objects.create(category=category, name="Week 4 race club")
        start = timezone.now().replace(microsecond=0) - timedelta(days=1)
        event = Event.objects.create(club=club, title="Completed race event", start_at=start,
                                     end_at=start+timedelta(hours=1), capacity=1)
        student = User.objects.create(name="Race student", email="week4-race-student@test.example",
                                      role="student", password_hash=HASH)
        admins = [User.objects.create(name=f"Race admin {i}", email=f"week4-race-{i}@test.example",
                                      role="admin", password_hash=HASH) for i in (1, 2)]
        row = EventRegistration.objects.create(event=event, user=student)
        args = [club.pk, event.pk, row.pk]
        barrier = Barrier(2)

        def submit(task):
            user, url, data = task
            try:
                client = Client()
                if client.post("/login/", {"email": user.email, "password": PASSWORD}).status_code != 302:
                    raise AssertionError("Race client login failed")
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pid = cursor.fetchone()[0]
                barrier.wait(timeout=20)
                response = client.post(reverse(url, args=args), data, follow=True)
                return pid, response.status_code
            finally:
                connections.close_all()

        try:
            tasks = [(admins[0], "manage_attendance_create", {"attended_at": start.isoformat()}),
                     (admins[1], "manage_registration_update", {"status": "cancelled"})]
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(submit, tasks))
            self.assertNotEqual(results[0][0], results[1][0])
            self.assertEqual([r[1] for r in results], [200, 200])
            row.refresh_from_db()
            marked = Attendance.objects.filter(registration=row).exists()
            self.assertIn((row.status, marked), [("confirmed", True), ("cancelled", False)])
        finally:
            Attendance.objects.filter(registration=row).delete()
            row.delete()
            event.delete()
            User.objects.filter(pk__in=[student.pk] + [u.pk for u in admins]).delete()
            club.delete()
            category.delete()
