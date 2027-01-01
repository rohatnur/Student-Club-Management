"""Checks added for the official Final Sprint. Run only on a disposable database."""
from django.db import IntegrityError, connection, transaction

from clubs.models import Attendance, Event, EventRegistration
from clubs.services import change_registration
from tests.integration import ScreenTests


class FinalSprintTests(ScreenTests):
    def test_final_jsonb_live_form_and_two_filters(self):
        self.login(self.officer)
        data = self.event_data(4)
        data.update(title="JSON event demo", location="Lab B-204",
                    tags="Workshop, Python, workshop", requirements="Bring a laptop.")
        self.redirect_ok(self.post("manage_event_create", [self.club.pk], data))
        event = Event.objects.get(title=data["title"])
        self.assertEqual(event.details["tags"], ["workshop", "python"])
        with connection.cursor() as cur:
            cur.execute("SELECT details->>'location' FROM events WHERE event_id=%s", [event.pk])
            self.assertEqual(cur.fetchone()[0], "Lab B-204")
        self.login(self.student)
        self.contains(self.get("event_list", data={"tag": "WORKSHOP"}), event.title)
        self.contains(self.get("event_list", data={"location": "lab b-204"}), event.title)
        self.assertNotIn(event.title, self.get("event_list", data={"tag": "unknown"}).content.decode())
        self.contains(self.get("event_detail", [event.pk]), "Bring a laptop.")
        self.login(self.officer)
        self.contains(self.get("manage_event_edit", [self.club.pk, event.pk]), "workshop, python")
        self.contains(self.post("manage_event_edit", [self.club.pk, event.pk],
                               {**data, "tags": "a,b,c,d,e,f"}), "Use at most 5 tags")
        event.refresh_from_db()
        self.assertEqual(event.details["location"], "Lab B-204")
        self.redirect_ok(self.post("manage_event_edit", [self.club.pk, event.pk], self.event_data(4)))
        event.refresh_from_db()
        self.assertEqual(event.details["location"], "Lab B-204")

    def test_final_membership_leave_and_remove(self):
        from clubs.models import Membership
        member = Membership.objects.create(user=self.student, club=self.club, status="approved")
        self.login(self.student)
        self.contains(self.get("my_memberships"), "Leave")
        self.redirect_ok(self.post("membership_withdraw", [member.pk]))
        member.refresh_from_db()
        self.assertEqual(member.status, "withdrawn")
        self.redirect_ok(self.post("membership_apply", [self.club.pk]))
        self.login(self.officer)
        self.redirect_ok(self.post("manage_membership_decide", [self.club.pk, member.pk], {"status": "approved"}))
        self.contains(self.get("manage_members", [self.club.pk]), "Remove")
        self.redirect_ok(self.post("manage_membership_decide", [self.club.pk, member.pk], {"status": "withdrawn"}))
        member.refresh_from_db()
        self.assertEqual(member.status, "withdrawn")

    def test_final_function_rollback_and_error_message(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                pk = change_registration(self.event.pk, self.student.pk, "confirmed", student_action=True)
                self.assertTrue(EventRegistration.objects.filter(pk=pk).exists())
                Event.objects.filter(pk=self.event.pk).update(capacity=0)
        self.assertFalse(EventRegistration.objects.filter(event=self.event).exists())
        self.login(self.student)
        self.contains(self.post("event_register", [self.event.pk], follow=True), "Registration confirmed.")
        self.contains(self.post("event_register", [self.event.pk], follow=True), "Already registered.")

    def test_final_trigger_and_null_json(self):
        EventRegistration.objects.create(event=self.event, user=self.student)
        EventRegistration.objects.create(event=self.event, user=self.other)
        with self.assertRaises(IntegrityError) as exc:
            with transaction.atomic():
                Event.objects.filter(pk=self.event.pk).update(capacity=1)
        self.assertEqual(exc.exception.__cause__.diag.constraint_name, "events_capacity_floor")
        self.event.refresh_from_db()
        self.assertEqual(self.event.capacity, 2)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Event.objects.filter(pk=self.event.pk).update(details=None)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Event.objects.filter(pk=self.event.pk).update(details=["not an object"])

    def test_final_student_attendance_notice_and_closed_admin_form(self):
        past = self.make_event(self.club, past=True)
        row = EventRegistration.objects.create(event=past, user=self.student)
        Attendance.objects.create(registration=row, attended_at=past.start_at)
        self.login(self.student)
        self.contains(self.get("event_detail", [past.pk]), "You attended this event.")
        self.login(self.admin)
        self.contains(self.get("manage_registrations", [self.club.pk, past.pk]), "registration is closed")

    def test_final_database_contract(self):
        from clubs.errors import database_message

        with connection.cursor() as cur:
            cur.execute("SELECT public.register_event(%s, %s)", [self.event.pk, self.student.pk])
            registration_id = cur.fetchone()[0]
        self.assertEqual(EventRegistration.objects.get(pk=registration_id).status, "confirmed")
        with self.assertRaises(IntegrityError) as duplicate:
            with transaction.atomic(), connection.cursor() as cur:
                cur.execute("SELECT public.register_event(%s, %s)", [self.event.pk, self.student.pk])
        self.assertEqual(database_message(duplicate.exception), "Already registered.")
        self.event.capacity = 1
        self.event.save(update_fields=["capacity"])
        with self.assertRaises(IntegrityError) as full:
            with transaction.atomic(), connection.cursor() as cur:
                cur.execute("SELECT public.register_event(%s, %s)", [self.event.pk, self.other.pk])
        self.assertEqual(full.exception.__cause__.diag.constraint_name, "event_registrations_capacity")
        self.assertEqual(database_message(full.exception), "This event is full.")
        self.assertFalse(EventRegistration.objects.filter(event=self.event, user=self.other).exists())
        change_registration(self.event.pk, self.student.pk, "cancelled", student_action=True)
        self.assertEqual(change_registration(self.event.pk, self.student.pk, "confirmed"), registration_id)
        with self.assertRaises(IntegrityError) as floor:
            with transaction.atomic():
                Event.objects.filter(pk=self.event.pk).update(capacity=0)
        self.assertEqual(database_message(floor.exception), "Capacity cannot be lower than confirmed registrations.")

    def test_final_restricted_login(self):
        with connection.cursor() as cur:
            cur.execute("""
                SELECT pg_has_role(current_user, 'club_app', 'USAGE'),
                       has_schema_privilege(current_user, 'public', 'CREATE'),
                       rolsuper, current_setting('TimeZone')
                FROM pg_roles WHERE rolname = current_user
            """)
            self.assertEqual(cur.fetchone(), (True, False, False, "Europe/Istanbul"))


    def test_final_empty_invalid_inputs_do_not_persist(self):
        from clubs.models import Category, User

        self.login(self.admin)
        missing = {"name": "", "email": "empty@test.example", "role": "student",
                   "password": "Demo-only!Test2026"}
        self.contains(self.post("user_create", data=missing), "This field is required.")
        self.assertFalse(User.objects.filter(email=missing["email"]).exists())
        self.contains(self.post("category_create", data={"name": "   "}, follow=True),
                      "This field is required.")
        self.assertFalse(Category.objects.filter(name="").exists())
        self.login(self.officer)
        original = Event.objects.count()
        for value in ("", "not a number", "2147483648", "0"):
            data = self.event_data()
            data["capacity"] = value
            response = self.post("manage_event_create", [self.club.pk], data)
            self.ok(response)
            self.assertEqual(Event.objects.count(), original)
        data = self.event_data()
        data["title"] = ""
        self.contains(self.post("manage_event_create", [self.club.pk], data),
                      "This field is required.")
        self.assertEqual(Event.objects.count(), original)

    def test_final_membership_decision_only_changes_scoped_member(self):
        from clubs.models import Membership

        officer = Membership.objects.get(user=self.officer, club=self.club)
        outside = Membership.objects.create(user=self.other, club=self.outside, status="approved")
        member = Membership.objects.create(user=self.student, club=self.club, status="approved")
        self.login(self.officer)
        self.assertEqual(self.post("manage_membership_decide", [self.club.pk, officer.pk],
                                   {"status": "withdrawn"}).status_code, 404)
        self.assertEqual(self.post("manage_membership_decide", [self.club.pk, outside.pk],
                                   {"status": "withdrawn"}).status_code, 404)
        self.redirect_ok(self.post("manage_membership_decide", [self.club.pk, member.pk],
                                   {"status": "withdrawn", "membership_role": "officer",
                                    "club_id": self.outside.pk, "user_id": self.other.pk}))
        for row in (officer, outside, member):
            row.refresh_from_db()
        self.assertEqual((officer.status, outside.status), ("approved", "approved"))
        self.assertEqual((member.status, member.membership_role, member.user_id, member.club_id),
                         ("withdrawn", "member", self.student.pk, self.club.pk))
