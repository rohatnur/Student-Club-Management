"""Week 3 HTTP checks using the original Sprint 1 PostgreSQL fixtures."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
import unittest

from django.db import connection, connections
from django.test import Client, SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from clubs.models import Announcement, Attendance, Category, Club, Event, EventRegistration, User
from tests.integration import ScreenTests, HASH, PASSWORD


class Week3Tests(ScreenTests):
    def test_week3_student_registration(self):
        self.login(self.student)
        self.assertEqual(self.get("event_register", [self.event.pk]).status_code, 405)
        self.contains(self.post("event_register", [self.event.pk], {"user_id": self.other.pk}, follow=True),
                      "Registration confirmed.")
        row = EventRegistration.objects.get(event=self.event, user=self.student)
        self.contains(self.post("event_register", [self.event.pk], follow=True), "Already registered")
        self.assertEqual(EventRegistration.objects.filter(event=self.event).count(), 1)
        from django.utils.html import strip_tags

        response = self.get("event_detail", [self.event.pk])
        self.ok(response)
        self.assertIn("1 of 2 places left", strip_tags(response.content.decode()))
        self.login(self.other)
        self.assertEqual(self.post("registration_cancel", [row.pk]).status_code, 404)
        self.assertNotIn(self.event.title, self.get("my_registrations").content.decode())
        self.login(self.student)
        self.contains(self.post("registration_cancel", [row.pk], follow=True), "Registration cancelled")
        row.refresh_from_db()
        self.assertEqual(row.status, "cancelled")
        self.contains(self.post("event_register", [self.event.pk], follow=True), "Registration confirmed")
        row.refresh_from_db()
        self.assertEqual(row.status, "confirmed")  # same primary key

    def test_week3_full_past_inactive(self):
        self.event.capacity = 1
        self.event.save(update_fields=["capacity"])
        self.login(self.student)
        self.post("event_register", [self.event.pk])
        self.login(self.other)
        self.contains(self.post("event_register", [self.event.pk], follow=True), "This event is full")
        self.assertEqual(EventRegistration.objects.filter(event=self.event).count(), 1)
        past = self.make_event(self.club, past=True)
        self.contains(self.post("event_register", [past.pk], follow=True), "Registration is closed")
        self.outside.status = "inactive"
        self.outside.save(update_fields=["status"])
        inactive = self.make_event(self.outside)
        self.contains(self.post("event_register", [inactive.pk], follow=True), "Registration is closed")
        self.assertFalse(EventRegistration.objects.filter(user=self.other).exists())

    def test_week3_capacity_edit_and_event_delete(self):
        first = EventRegistration.objects.create(event=self.event, user=self.student)
        second = EventRegistration.objects.create(event=self.event, user=self.other)
        self.login(self.officer)
        args = [self.club.pk, self.event.pk]
        self.contains(self.post("manage_event_edit", args, self.event_data(1)), "Capacity cannot be lower")
        self.event.refresh_from_db()
        self.assertEqual(self.event.capacity, 2)
        self.post("manage_registration_update", args+[second.pk], {"status": "cancelled"})
        self.post("manage_event_edit", args, self.event_data(1))
        self.event.refresh_from_db()
        self.assertEqual(self.event.capacity, 1)
        self.contains(self.post("manage_event_delete", args, follow=True), "related records exist")
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_week3_management_scope_and_crud(self):
        args = [self.club.pk, self.event.pk]
        outside_event = self.make_event(self.outside)
        self.login(self.student)
        self.assertEqual(self.get("manage_registrations", args).status_code, 403)
        self.login(self.admin)
        self.contains(self.post("manage_registration_create", args, {"user_id": self.student.pk}, follow=True),
                      "Registration created")
        row = EventRegistration.objects.get(event=self.event, user=self.student)
        self.contains(self.post("manage_registration_create", args, {"user_id": self.student.pk}, follow=True),
                      "already exists")
        self.contains(self.get("manage_registrations", args), self.student.email)
        self.login(self.officer)
        self.assertEqual(self.get("manage_registrations", [self.outside.pk, outside_event.pk]).status_code, 404)
        self.assertEqual(self.get("manage_registrations", [self.club.pk, outside_event.pk]).status_code, 404)
        self.assertEqual(self.post("manage_registration_create", args, {"user_id": self.other.pk}).status_code, 403)
        self.assertEqual(self.post("manage_registration_delete", args+[row.pk]).status_code, 403)
        self.contains(self.post("manage_registration_update", args+[row.pk], {"status": "cancelled"}, follow=True),
                      "Registration updated")
        row.refresh_from_db()
        self.assertEqual(row.status, "cancelled")
        self.contains(self.post("manage_registration_update", args+[row.pk], {"status": "confirmed"}, follow=True),
                      "Registration updated")
        self.login(self.admin)
        self.post("manage_registration_delete", args+[row.pk])
        self.assertFalse(EventRegistration.objects.filter(pk=row.pk).exists())

    def test_week3_attendance_guard_and_counters(self):
        first = EventRegistration.objects.create(event=self.event, user=self.student)
        second = EventRegistration.objects.create(event=self.event, user=self.other, status="cancelled")
        Attendance.objects.create(registration=first)
        self.login(self.student)
        self.contains(self.post("registration_cancel", [first.pk], follow=True), "with attendance cannot")
        self.login(self.admin)
        args = [self.club.pk, self.event.pk]
        self.contains(self.post("manage_registration_update", args+[first.pk], {"status": "cancelled"}, follow=True),
                      "with attendance cannot")
        self.contains(self.post("manage_registration_delete", args+[first.pk], follow=True), "with attendance cannot")
        response = self.get("manage_registrations", args)
        self.ok(response)
        html = response.content.decode()
        # Week 5 UI presents the same counts in four cards.
        for value, label in (("1 / 2", "Confirmed"), ("1", "Cancelled"),
                             ("1", "Attended"), ("1", "Places left")):
            SimpleTestCase().assertInHTML(
                f'<div class="counter"><strong>{value}</strong><span>{label}</span></div>',
                html, count=1
            )
        first.refresh_from_db()
        self.assertEqual(first.status, "confirmed")
        self.assertTrue(Attendance.objects.filter(registration=first).exists())

    def test_week3_announcement_crud_scope(self):
        args = [self.club.pk]
        data = {"title": "Workshop update", "content": "Bring your laptop.", "author_id": self.admin.pk,
                "club_id": self.outside.pk}
        self.login(self.officer)
        self.assertEqual(self.get("manage_announcements", [self.outside.pk]).status_code, 404)
        self.contains(self.post("manage_announcement_create", args, {"title": "", "content": ""}), "required")
        self.contains(self.post("manage_announcement_create", args, data, follow=True), "Workshop update")
        row = Announcement.objects.get(title=data["title"])
        self.assertEqual(row.club_id, self.club.pk)
        self.assertEqual(row.author_id, self.officer.pk)
        self.login(self.student)
        self.contains(self.get("club_detail", args), "Bring your laptop.")
        self.assertEqual(self.post("manage_announcement_delete", args+[row.pk]).status_code, 403)
        self.login(self.admin)
        self.post("manage_announcement_edit", args+[row.pk], {"title": "Updated", "content": "Updated text"})
        row.refresh_from_db()
        self.assertEqual(row.title, "Updated")
        self.assertEqual(row.author_id, self.officer.pk)
        self.assertEqual(self.get("manage_announcement_edit", [self.outside.pk, row.pk]).status_code, 404)
        self.post("manage_announcement_delete", args+[row.pk])
        self.assertFalse(Announcement.objects.filter(pk=row.pk).exists())

    def test_week3_csrf_and_invalid_status(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/login/")
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/login/", {"email": self.student.email, "password": PASSWORD,
                                               "csrfmiddlewaretoken": token}).status_code, 302)
        self.assertEqual(client.post(reverse("event_register", args=[self.event.pk])).status_code, 403)
        self.login(self.admin)
        row = EventRegistration.objects.create(event=self.event, user=self.student)
        args = [self.club.pk, self.event.pk, row.pk]
        self.post("manage_registration_update", args, {"status": "attended"})
        row.refresh_from_db()
        self.assertEqual(row.status, "confirmed")


class LastPlaceTest(unittest.TestCase):
    def test_two_http_requests_one_place(self):
        # This fixture is committed: each thread uses its own PostgreSQL connection.
        category = Category.objects.create(name="Week 3 race test")
        club = Club.objects.create(category=category, name="Week 3 race club")
        start = timezone.now() + timedelta(days=1)
        event = Event.objects.create(club=club, title="Last place", start_at=start,
                                     end_at=start+timedelta(hours=1), capacity=1)
        users = [User.objects.create(name=f"Race student {i}", email=f"race{i}@test.example",
                                     role="student", password_hash=HASH) for i in (1, 2)]
        barrier = Barrier(2)

        def register(user):
            try:
                client = Client()
                login = client.post("/login/", {"email": user.email, "password": PASSWORD})
                if login.status_code != 302:
                    raise AssertionError("Concurrent client login failed")
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pid = cursor.fetchone()[0]
                barrier.wait(timeout=20)
                response = client.post(reverse("event_register", args=[event.pk]), follow=True)
                return pid, response.status_code, response.content.decode()
            finally:
                connections.close_all()

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(register, users))
            self.assertNotEqual(results[0][0], results[1][0])
            self.assertEqual([r[1] for r in results], [200, 200])
            self.assertEqual(sum("Registration confirmed." in r[2] for r in results), 1)
            self.assertEqual(sum("This event is full." in r[2] for r in results), 1)
            with connection.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM event_registrations WHERE event_id=%s AND status=%s",
                               [event.pk, "confirmed"])
                self.assertEqual(cursor.fetchone()[0], 1)
        finally:
            EventRegistration.objects.filter(event=event).delete()
            event.delete()
            User.objects.filter(pk__in=[u.pk for u in users]).delete()
            club.delete()
            category.delete()
