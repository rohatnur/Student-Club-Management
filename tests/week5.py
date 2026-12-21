from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db import connection, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from clubs.models import Announcement, Attendance, Club, Event, EventRegistration, Membership, User
from tests.week4 import REPORT_FIELDS, REPORT_SQL


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def post(client, name, args=(), data=None):
    fields = dict(data or {})
    fields["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
    return client.post(reverse(name, args=args), fields)


def login(email, dashboard):
    client = Client(enforce_csrf_checks=True)
    require(client.get(reverse("login")).status_code == 200, "Login page failed.")
    response = client.post(reverse("login"), {
        "email": email, "password": "Demo1234",
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    }, follow=True)
    require(response.status_code == 200 and response.redirect_chain
            and response.redirect_chain[-1][0] == reverse(dashboard),
            f"Wrong dashboard: {email}; HTTP {response.status_code}; redirects {response.redirect_chain}")
    return client


def event_data(title, start):
    return {"title": title, "capacity": 3,
            "start_at": start.strftime("%Y-%m-%dT%H:%M"),
            "end_at": (start + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")}


def check_reports(client, day, event_id, student_id):
    response = client.get(reverse("reports"), {"start_date": day.isoformat(), "end_date": day.isoformat()})
    require(response.status_code == 200 and response.context["reports_valid"], "Report page failed.")
    start = datetime.combine(day, time.min)
    for key, fields in REPORT_FIELDS.items():
        params = (start, start + timedelta(days=1)) if key in ("r03", "r04") else ()
        with connection.cursor() as cursor:
            cursor.execute(REPORT_SQL[key], params)
            expected = cursor.fetchall()
        actual = [tuple(row[field] for field in fields) for row in response.context[key]]
        require(actual == expected, f"{key.upper()} does not match SQL.")
    rates = {row["event_id"]: row["attendance_rate"] for row in response.context["r05"]}
    require(rates.get(event_id) == Decimal("100"), "New event attendance rate should be 100%.")
    counts = {row["user_id"]: row["attended_events"] for row in response.context["r03"]}
    require(counts.get(student_id, 0) >= 1, "Student attendance missing from R03.")
    require(b"Final demo workshop" in response.content, "New event missing from report page.")


def run_workflow(write):
    student = login("student1@example.com", "club_list")
    officer = login("officer1@example.com", "my_clubs")
    admin = login("admin@example.com", "user_list")
    outsider = login("officer2@example.com", "my_clubs")
    write("Seeded student, officer and admin login/dashboard: OK")

    user = User.objects.get(email="student1@example.com")
    officer_user = User.objects.get(email="officer1@example.com")
    club = Club.objects.get(name="Music Club")
    title = "Final demo workshop"

    with transaction.atomic():
        require(post(student, "membership_apply", [club.pk]).status_code == 302, "Application failed.")
        membership = Membership.objects.get(user=user, club=club)
        require(membership.status == "pending", "Application was not pending.")
        require(post(officer, "manage_membership_decide", [club.pk, membership.pk],
                     {"status": "approved"}).status_code == 302, "Approval failed.")
        membership.refresh_from_db()
        require(membership.status == "approved", "Approval was not saved.")
        require(student.get(reverse("my_memberships")).status_code == 200, "Membership page failed.")
        write("Student application and officer approval: OK")

        start = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        require(post(officer, "manage_event_create", [club.pk], event_data(title, start)).status_code == 302,
                "Event creation failed.")
        event = Event.objects.get(club=club, title=title)
        require(post(officer, "manage_announcement_create", [club.pk],
                     {"title": "Final demo notice", "content": "Workshop confirmed."}).status_code == 302,
                "Announcement creation failed.")
        require(Announcement.objects.filter(club=club, author=officer_user, title="Final demo notice").exists(),
                "Announcement was not saved.")
        page = student.get(reverse("club_detail", args=[club.pk]))
        require(page.status_code == 200 and b"Final demo notice" in page.content, "Announcement not visible.")
        require(post(student, "event_register", [event.pk]).status_code == 302, "Registration failed.")
        registration = EventRegistration.objects.get(event=event, user=user)
        require(registration.status == "confirmed", "Registration was not confirmed.")
        require(post(student, "registration_cancel", [registration.pk]).status_code == 302, "Cancel failed.")
        registration.refresh_from_db()
        require(registration.status == "cancelled", "Cancel was not saved.")
        require(post(student, "event_register", [event.pk]).status_code == 302, "Re-registration failed.")
        registration.refresh_from_db()
        require(registration.status == "confirmed", "Re-registration did not reuse the record.")
        write("Event, announcement, sign-up, cancel and re-register: OK")

        args = [club.pk, event.pk, registration.pk]
        require(post(officer, "manage_attendance_create", args,
                     {"attended_at": start.isoformat()}).status_code == 302, "Attendance response failed.")
        require(not Attendance.objects.filter(registration=registration).exists(), "Future attendance was saved.")
        # Move the demo event into the past instead of waiting two days.
        past = (timezone.now() - timedelta(days=1)).replace(second=0, microsecond=0)
        require(post(officer, "manage_event_edit", [club.pk, event.pk], event_data(title, past)).status_code == 302,
                "Event date edit failed.")
        event.refresh_from_db()
        require(event.end_at < timezone.now(), "Demo event has not ended.")
        require(post(officer, "manage_attendance_create", args,
                     {"attended_at": event.start_at.isoformat()}).status_code == 302, "Attendance request failed.")
        require(Attendance.objects.filter(registration=registration, attended_at=event.start_at).count() == 1,
                "Attendance was not saved.")
        page = student.get(reverse("my_attendance"))
        require(page.status_code == 200 and title.encode() in page.content, "Student history missing event.")
        write("Completed attendance and student history: OK")

        require(student.get(reverse("reports")).status_code == 403, "Student may view reports.")
        require(outsider.get(reverse("manage_attendance", args=[club.pk, event.pk])).status_code == 404,
                "Unassigned officer may view attendance.")
        require(post(outsider, "manage_attendance_delete", args).status_code == 404,
                "Unassigned officer may delete attendance.")
        require(Attendance.objects.filter(registration=registration).exists(), "Attendance was removed.")
        page = officer.get(reverse("reports"), {"start_date": past.date(), "end_date": past.date()})
        require(page.status_code == 200 and page.context["reports_valid"], "Officer reports failed.")
        allowed = set(Membership.objects.filter(user=officer_user, membership_role="officer",
                                                status="approved").values_list("club_id", flat=True))
        for key in ("r01", "r02", "r04", "r05"):
            require(all(row["club_id"] in allowed for row in page.context[key]),
                    f"Outside club in officer {key.upper()} report.")
        write("Role and assigned-club checks: OK")

        check_reports(admin, past.date(), event.pk, user.pk)
        write("Admin reports R01-R05 match PostgreSQL after full workflow: OK")
        transaction.set_rollback(True)

    require(not Event.objects.filter(club=club, title=title).exists(), "Test event was not rolled back.")
    require(not Membership.objects.filter(user=user, club=club).exists(), "Test membership was not rolled back.")
    require(not Announcement.objects.filter(club=club, title="Final demo notice").exists(),
            "Test announcement was not rolled back.")
    write("Workflow rows rolled back; seed data preserved.")
