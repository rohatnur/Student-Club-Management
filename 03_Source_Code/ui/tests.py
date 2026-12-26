"""
Frontend tests. They run without a database (mock data layer, signed-cookie
sessions):  python manage.py test ui
"""
import re

from django.test import Client, SimpleTestCase

from .services import get_backend

PASSWORD = "Password1"
ADMIN = "admin@club.test"
OFFICER1 = "officer1@club.test"   # Robotics Club
OFFICER2 = "officer2@club.test"   # Photography Club
STUDENT1 = "student1@club.test"   # active in Robotics, pending in Photography
STUDENT2 = "student2@club.test"
STUDENT4 = "student4@club.test"   # no memberships


class Base(SimpleTestCase):
    def setUp(self):
        get_backend().reset()
        self.client = Client()

    def login(self, email, client=None):
        c = client or self.client
        response = c.post("/login/", {"email": email, "password": PASSWORD})
        self.assertEqual(response.status_code, 302, f"login failed for {email}")
        return c

    def text(self, response):
        return response.content.decode()


class AuthTests(Base):
    def test_anonymous_is_sent_to_login(self):
        for url in ["/clubs/", "/my/memberships/", "/manage/users/", "/manage/events/", "/profile/", "/reports/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response["Location"].startswith("/login/?next="), url)

    def test_role_start_pages(self):
        for email, target in [(STUDENT1, "/clubs/"), (OFFICER1, "/manage/clubs/"), (ADMIN, "/manage/users/")]:
            c = Client()
            response = c.post("/login/", {"email": email, "password": PASSWORD})
            self.assertEqual(response["Location"], target)
            self.assertEqual(c.get(target).status_code, 200)

    def test_wrong_password_shows_message_and_no_session(self):
        response = self.client.post("/login/", {"email": STUDENT1, "password": "wrong-password"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Email or password is incorrect.", self.text(response))
        self.assertEqual(self.client.get("/clubs/").status_code, 302)

    def test_login_form_requires_both_fields(self):
        response = self.client.post("/login/", {"email": "", "password": ""})
        self.assertEqual(response.status_code, 200)
        self.assertIn("This field is required.", self.text(response))

    def test_external_next_is_ignored(self):
        response = self.client.post("/login/?next=https://evil.example/", {"email": STUDENT1, "password": PASSWORD})
        self.assertEqual(response["Location"], "/clubs/")

    def test_internal_next_is_used(self):
        response = self.client.post("/login/?next=/my/memberships/", {"email": STUDENT1, "password": PASSWORD})
        self.assertEqual(response["Location"], "/my/memberships/")

    def test_logout_is_post_only(self):
        self.login(STUDENT1)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertEqual(self.client.post("/logout/").status_code, 302)
        self.assertEqual(self.client.get("/clubs/").status_code, 302)

    def test_csrf_is_enforced_on_writes(self):
        logged_in = self.login(ADMIN, Client())
        strict = Client(enforce_csrf_checks=True)
        strict.cookies = logged_in.cookies      # same session, but no CSRF token is sent
        response = strict.post("/manage/categories/new/", {"name": "No token"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual([c["name"] for c in get_backend().list("categories")].count("No token"), 0)

    def test_user_deleted_while_logged_in_is_logged_out(self):
        self.login(STUDENT4)
        get_backend().delete("users", 7)
        self.assertEqual(self.client.get("/clubs/").status_code, 302)


class StudentTests(Base):
    def test_club_list_shows_only_active_clubs(self):
        self.login(STUDENT1)
        page = self.text(self.client.get("/clubs/"))
        self.assertIn("Robotics Club", page)
        self.assertNotIn("Basketball Club", page)

    def test_inactive_club_detail_is_404_for_student(self):
        self.login(STUDENT1)
        self.assertEqual(self.client.get("/clubs/4/").status_code, 404)

    def test_apply_withdraw_reapply_cycle(self):
        self.login(STUDENT4)
        page = self.text(self.client.get("/clubs/3/"))
        self.assertIn("Apply to join", page)
        self.client.post("/clubs/3/apply/")
        m = get_backend().find_membership(7, 3)
        self.assertEqual(m["status"], "pending")
        self.assertIn("Withdraw", self.text(self.client.get("/clubs/3/")))
        self.client.post(f"/my/memberships/{m['id']}/withdraw/")
        self.assertEqual(get_backend().get("memberships", m["id"])["status"], "withdrawn")
        self.assertIn("Reapply", self.text(self.client.get("/my/memberships/")))
        self.client.post(f"/my/memberships/{m['id']}/reapply/")
        self.assertEqual(get_backend().get("memberships", m["id"])["status"], "pending")

    def test_duplicate_application_is_rejected_with_message(self):
        self.login(STUDENT4)
        self.client.post("/clubs/3/apply/")
        response = self.client.post("/clubs/3/apply/", follow=True)
        self.assertIn("already have a membership record", self.text(response))
        self.assertEqual(len(get_backend().list_memberships(user_id=7, club_id=3)), 1)

    def test_cannot_apply_to_inactive_club(self):
        self.login(STUDENT4)
        response = self.client.post("/clubs/4/apply/", follow=True)
        self.assertIn("not accepting applications", self.text(response))
        self.assertIsNone(get_backend().find_membership(7, 4))

    def test_cannot_touch_another_students_membership(self):
        self.login(STUDENT4)
        self.assertEqual(self.client.post("/my/memberships/2/withdraw/").status_code, 403)
        self.assertEqual(get_backend().get("memberships", 2)["status"], "pending")
        self.assertEqual(self.client.post("/my/memberships/5/reapply/").status_code, 403)

    def test_invalid_state_changes_give_messages(self):
        self.login(STUDENT1)  # membership 1 is active, 4 is pending
        response = self.client.post("/my/memberships/1/reapply/", follow=True)
        self.assertIn("Only withdrawn or rejected", self.text(response))

    def test_my_memberships_lists_status_and_buttons(self):
        self.login(STUDENT1)
        page = self.text(self.client.get("/my/memberships/"))
        self.assertIn("Robotics Club", page)
        self.assertIn("Photography Club", page)
        self.assertEqual(page.count(">Withdraw<"), 2)

    def test_student_blocked_from_manage_and_reports(self):
        self.login(STUDENT1)
        for url in ["/manage/users/", "/manage/clubs/", "/manage/events/", "/manage/memberships/",
                    "/manage/categories/", "/manage/clubs/1/", "/reports/", "/manage/events/1/registrations/"]:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertIn("can't open this page", self.text(self.client.get("/manage/users/")))

    def test_student_cannot_post_admin_forms(self):
        self.login(STUDENT1)
        self.assertEqual(self.client.post("/manage/categories/new/", {"name": "Hack"}).status_code, 403)
        self.assertEqual(self.client.post("/manage/users/7/delete/").status_code, 403)
        self.assertEqual(self.client.post("/manage/memberships/2/decision/", {"decision": "active"}).status_code, 403)


class OfficerTests(Base):
    def test_officer_sees_only_assigned_clubs(self):
        self.login(OFFICER1)
        page = self.text(self.client.get("/manage/clubs/"))
        self.assertIn("Robotics Club", page)
        self.assertNotIn("Photography Club", page)

    def test_officer_cannot_open_other_club(self):
        self.login(OFFICER1)
        self.assertEqual(self.client.get("/manage/clubs/2/").status_code, 403)
        self.assertEqual(self.client.get("/manage/clubs/99/").status_code, 404)

    def test_pending_and_member_lists(self):
        self.login(OFFICER1)
        page = self.text(self.client.get("/manage/clubs/1/"))
        self.assertIn("Ayse Korkmaz", page)    # pending
        self.assertIn("Can Yildiz", page)      # active member
        self.assertEqual(page.count(">Approve<"), 2)

    def test_approve_and_reject(self):
        self.login(OFFICER1)
        self.client.post("/manage/memberships/2/decision/", {"decision": "active"})
        self.client.post("/manage/memberships/3/decision/", {"decision": "rejected"})
        self.assertEqual(get_backend().get("memberships", 2)["status"], "active")
        self.assertEqual(get_backend().get("memberships", 3)["status"], "rejected")

    def test_decision_twice_is_refused(self):
        self.login(OFFICER1)
        self.client.post("/manage/memberships/2/decision/", {"decision": "active"})
        response = self.client.post("/manage/memberships/2/decision/", {"decision": "rejected"}, follow=True)
        self.assertIn("already decided", self.text(response))
        self.assertEqual(get_backend().get("memberships", 2)["status"], "active")

    def test_bad_decision_value_refused(self):
        self.login(OFFICER1)
        response = self.client.post("/manage/memberships/2/decision/", {"decision": "withdrawn"}, follow=True)
        self.assertIn("approve or reject", self.text(response))
        self.assertEqual(get_backend().get("memberships", 2)["status"], "pending")

    def test_other_clubs_officer_cannot_decide(self):
        self.login(OFFICER2)
        self.assertEqual(self.client.post("/manage/memberships/2/decision/", {"decision": "active"}).status_code, 403)
        self.assertEqual(get_backend().get("memberships", 2)["status"], "pending")

    def test_edit_club_details(self):
        self.login(OFFICER1)
        response = self.client.post("/manage/clubs/1/", {"name": "Robotics & AI Club", "description": "New text"})
        self.assertEqual(response.status_code, 302)
        club = get_backend().get("clubs", 1)
        self.assertEqual((club["name"], club["description"]), ("Robotics & AI Club", "New text"))
        self.assertEqual((club["category_id"], club["officer_id"], club["status"]), (1, 2, "active"))

    def test_edit_club_validation_and_duplicate(self):
        self.login(OFFICER1)
        response = self.client.post("/manage/clubs/1/", {"name": "x" * 101, "description": ""})
        self.assertEqual(response.status_code, 200)
        self.assertIn("at most 100 characters", self.text(response))
        self.assertEqual(get_backend().get("clubs", 1)["name"], "Robotics Club")
        response = self.client.post("/manage/clubs/1/", {"name": "photography club", "description": ""})
        self.assertIn("club with this name already exists", self.text(response))
        response = self.client.post("/manage/clubs/1/", {"name": "   ", "description": ""})
        self.assertIn("This field is required.", self.text(response))

    def test_officer_event_scope(self):
        self.login(OFFICER1)
        page = self.text(self.client.get("/manage/events/"))
        self.assertIn("Intro to Arduino", page)
        self.assertNotIn("Campus photo walk", page)
        self.assertEqual(self.client.get("/manage/events/2/edit/").status_code, 403)
        self.assertEqual(self.client.post("/manage/events/2/delete/").status_code, 403)
        self.assertEqual(self.client.get("/manage/events/2/attendance/").status_code, 403)

    def test_officer_cannot_create_event_for_other_club(self):
        self.login(OFFICER1)
        data = {"club_id": "2", "title": "Sneaky", "description": "", "event_date": "2027-03-01",
                "location": "", "capacity": "10"}
        response = self.client.post("/manage/events/new/", data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Select a valid option", self.text(response))
        self.assertFalse([e for e in get_backend().list("events") if e["title"] == "Sneaky"])
        data["club_id"] = "1"
        self.assertEqual(self.client.post("/manage/events/new/", data).status_code, 302)

    def test_officer_without_club_cannot_create_events(self):
        c = Client()
        get_backend().create("users", {"full_name": "No Club", "email": "noclub@club.test", "role": "officer",
                                       "password": PASSWORD})
        c.post("/login/", {"email": "noclub@club.test", "password": PASSWORD})
        self.assertIn("not assigned to a club", self.text(c.get("/manage/events/")))
        response = c.get("/manage/events/new/", follow=True)
        self.assertIn("not assigned to a club", self.text(response))
        self.assertIn("not assigned to a club", self.text(c.get("/manage/clubs/")))


class AdminTests(Base):
    def setUp(self):
        super().setUp()
        self.login(ADMIN)

    def user_data(self, **kw):
        data = {"full_name": "New Person", "email": "new@club.test", "role": "student", "password": "longenough1"}
        data.update(kw)
        return data

    # A01 users
    def test_users_list_never_shows_passwords(self):
        page = self.text(self.client.get("/manage/users/"))
        self.assertIn("student1@club.test", page)
        self.assertNotIn(PASSWORD, page)
        self.assertNotRegex(page.lower(), r"password_hash|password hash")

    def test_user_create_validation(self):
        r = self.client.post("/manage/users/new/", self.user_data(password="short"))
        self.assertIn("at least 8 characters", self.text(r))
        r = self.client.post("/manage/users/new/", self.user_data(email="not-an-email"))
        self.assertIn("valid email", self.text(r))
        r = self.client.post("/manage/users/new/", self.user_data(full_name="n" * 101))
        self.assertIn("at most 100 characters", self.text(r))
        r = self.client.post("/manage/users/new/", self.user_data(email="e" * 250 + "@x.com"))
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/manage/users/new/", self.user_data(role="superuser"))
        self.assertIn("Select a valid option", self.text(r))
        r = self.client.post("/manage/users/new/", self.user_data(role=""))
        self.assertIn("Select a role.", self.text(r))
        self.assertEqual(len(get_backend().list("users")), 7)

    def test_user_create_edit_and_login(self):
        self.assertEqual(self.client.post("/manage/users/new/", self.user_data()).status_code, 302)
        user = [u for u in get_backend().list("users") if u["email"] == "new@club.test"][0]
        self.assertNotIn("password", user)
        # edit without password keeps the old one
        self.client.post(f"/manage/users/{user['id']}/edit/", self.user_data(full_name="Renamed", password=""))
        self.assertEqual(get_backend().get("users", user["id"])["full_name"], "Renamed")
        self.assertIsNotNone(get_backend().authenticate("new@club.test", "longenough1"))
        # edit with a new password replaces it
        self.client.post(f"/manage/users/{user['id']}/edit/", self.user_data(full_name="Renamed", password="another-pass"))
        self.assertIsNone(get_backend().authenticate("new@club.test", "longenough1"))
        self.assertIsNotNone(get_backend().authenticate("new@club.test", "another-pass"))

    def test_edit_form_never_prefills_password(self):
        page = self.text(self.client.get("/manage/users/4/edit/"))
        self.assertNotIn(PASSWORD, page)
        self.assertRegex(page, r'type="password"[^>]*>')
        self.assertNotRegex(page, r'type="password"[^>]*value=')

    def test_duplicate_email_message(self):
        r = self.client.post("/manage/users/new/", self.user_data(email="STUDENT1@club.test"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("user with this email already exists", self.text(r))

    def test_delete_user_rules(self):
        page = self.text(self.client.get("/manage/users/"))
        self.assertIn("Can&#x27;t delete: used by", page)  # referenced users are explained, not deletable
        r = self.client.post("/manage/users/4/delete/", follow=True)
        self.assertIn("Cannot delete: still used by", self.text(r))
        self.assertIsNotNone(get_backend().get("users", 4))
        r = self.client.post("/manage/users/1/delete/", follow=True)
        self.assertIn("this is your own account", self.text(r))
        self.assertIsNotNone(get_backend().get("users", 1))
        self.client.post("/manage/users/7/delete/")
        self.assertIsNone(get_backend().get("users", 7))

    def test_admin_cannot_change_own_role(self):
        r = self.client.post("/manage/users/1/edit/", self.user_data(full_name="Selin", email=ADMIN, role="student", password=""))
        self.assertIn("cannot change your own role", self.text(r))
        self.assertEqual(get_backend().get("users", 1)["role"], "admin")

    # A02 categories
    def test_category_crud_and_rules(self):
        self.assertEqual(self.client.post("/manage/categories/new/", {"name": "Music"}).status_code, 302)
        r = self.client.post("/manage/categories/new/", {"name": "music"})
        self.assertIn("category with this name already exists", self.text(r))
        r = self.client.post("/manage/categories/new/", {"name": "c" * 101})
        self.assertIn("at most 100", self.text(r))
        r = self.client.post("/manage/categories/1/delete/", follow=True)
        self.assertIn("still used by 1 club", self.text(r))
        self.client.post("/manage/categories/5/delete/")
        self.assertIsNone(get_backend().get("categories", 5))
        self.client.post("/manage/categories/4/edit/", {"name": "Academics"})
        self.assertEqual(get_backend().get("categories", 4)["name"], "Academics")

    # A03 clubs
    def club_data(self, **kw):
        data = {"name": "Debate Club", "description": "Weekly debates", "category_id": "4", "status": "active", "officer_id": ""}
        data.update(kw)
        return data

    def test_club_crud_and_rules(self):
        self.assertEqual(self.client.post("/manage/clubs/new/", self.club_data()).status_code, 302)
        club = [c for c in get_backend().list("clubs") if c["name"] == "Debate Club"][0]
        self.assertIsNone(club["officer_id"])
        r = self.client.post("/manage/clubs/new/", self.club_data(category_id=""))
        self.assertIn("Select a category.", self.text(r))
        r = self.client.post("/manage/clubs/new/", self.club_data(category_id="99"))
        self.assertIn("Select a valid option", self.text(r))
        r = self.client.post("/manage/clubs/new/", self.club_data(officer_id="4"))   # a student
        self.assertIn("Select a valid option", self.text(r))
        r = self.client.post("/manage/clubs/1/delete/", follow=True)
        self.assertIn("Cannot delete", self.text(r))
        self.client.post("/manage/clubs/4/delete/")
        self.assertIsNone(get_backend().get("clubs", 4))
        self.client.post(f"/manage/clubs/{club['id']}/edit/", self.club_data(status="inactive", officer_id="3"))
        self.assertEqual(get_backend().get("clubs", club["id"])["officer_id"], 3)

    # A04 memberships + assignment
    def test_membership_crud_and_unique(self):
        r = self.client.post("/manage/memberships/new/", {"user_id": "4", "club_id": "1", "status": "pending"})
        self.assertIn("already has a membership record", self.text(r))
        r = self.client.post("/manage/memberships/new/", {"user_id": "7", "club_id": "1", "status": "active"})
        self.assertEqual(r.status_code, 302)
        r = self.client.post("/manage/memberships/new/", {"user_id": "7", "club_id": "2", "status": "bogus"})
        self.assertIn("Select a valid option", self.text(r))
        r = self.client.post("/manage/memberships/new/", {"user_id": "2", "club_id": "2", "status": "pending"})  # an officer
        self.assertIn("Select a valid option", self.text(r))
        self.client.post("/manage/memberships/2/edit/", {"user_id": "5", "club_id": "1", "status": "active"})
        self.assertEqual(get_backend().get("memberships", 2)["status"], "active")
        self.client.post("/manage/memberships/6/delete/")
        self.assertIsNone(get_backend().get("memberships", 6))

    def test_assign_officer(self):
        self.client.post("/manage/assign-officer/", {"club_id": "3", "officer_id": "3"})
        self.assertEqual(get_backend().get("clubs", 3)["officer_id"], 3)
        self.client.post("/manage/assign-officer/", {"club_id": "3", "officer_id": ""})
        self.assertIsNone(get_backend().get("clubs", 3)["officer_id"])
        r = self.client.post("/manage/assign-officer/", {"club_id": "3", "officer_id": "4"}, follow=True)  # student
        self.assertIn("Select a valid option", self.text(r))
        self.assertIsNone(get_backend().get("clubs", 3)["officer_id"])
        self.assertEqual(self.client.get("/manage/assign-officer/").status_code, 405)
        page = self.text(self.client.get("/manage/memberships/"))
        self.assertIn("Officer assignment", page)

    # A05 / O03 events
    def event_data(self, **kw):
        data = {"club_id": "1", "title": "Soldering night", "description": "", "event_date": "2027-03-05",
                "location": "Lab", "capacity": "12"}
        data.update(kw)
        return data

    def test_event_crud_and_validation(self):
        self.assertEqual(self.client.post("/manage/events/new/", self.event_data()).status_code, 302)
        for bad, expect in [({"capacity": "0"}, "at least 1"), ({"capacity": "-4"}, "at least 1"),
                            ({"capacity": "abc"}, "whole number"), ({"capacity": "1.5"}, "whole number"),
                            ({"capacity": ""}, "Enter the capacity"), ({"title": ""}, "required"),
                            ({"title": "t" * 151}, "at most 150"), ({"event_date": ""}, "Enter the event date"),
                            ({"event_date": "31/12/2027"}, "valid date"), ({"event_date": "2027-02-30"}, "valid date"),
                            ({"club_id": ""}, "Select a club.")]:
            r = self.client.post("/manage/events/new/", self.event_data(**bad))
            self.assertEqual(r.status_code, 200, bad)
            self.assertIn(expect, self.text(r), bad)
        self.assertEqual(len(get_backend().list("events")), 4)
        self.client.post("/manage/events/2/edit/", self.event_data(club_id="2", title="Photo walk 2", capacity="20"))
        self.assertEqual(get_backend().get("events", 2)["title"], "Photo walk 2")

    def test_event_with_registrations_cannot_be_deleted(self):
        r = self.client.post("/manage/events/1/delete/", follow=True)
        self.assertIn("still used by 1 registration", self.text(r))
        self.assertIsNotNone(get_backend().get("events", 1))
        self.client.post("/manage/events/3/delete/")
        self.assertIsNone(get_backend().get("events", 3))

    def test_form_pages_render_client_validation_attributes(self):
        page = self.text(self.client.get("/manage/events/new/"))
        for attr in ['maxlength="150"', 'min="1"', 'type="date"', "data-validate", "novalidate", "csrfmiddlewaretoken"]:
            self.assertIn(attr, page)
        page = self.text(self.client.get("/manage/users/new/"))
        for attr in ['maxlength="100"', 'maxlength="254"', 'minlength="8"', 'type="email"', 'type="password"']:
            self.assertIn(attr, page)


class NavigationTests(Base):
    """Every menu item and every link on those pages must open (no broken links)."""

    def crawl(self, email):
        c = Client()
        self.login(email, c)
        seen = set()
        queue = re.findall(r'<a href="(/[^"]*)"', self.text(c.get("/", follow=True)))
        broken = []
        while queue:
            url = queue.pop()
            if url in seen or url.startswith("/static/"):
                continue
            seen.add(url)
            response = c.get(url, follow=True)
            if response.status_code != 200:
                broken.append((url, response.status_code))
                continue
            queue.extend(re.findall(r'href="(/[^"#]*)"', self.text(response)))
        return seen, broken

    def test_no_broken_links_for_each_role(self):
        for email in (STUDENT1, OFFICER1, ADMIN):
            seen, broken = self.crawl(email)
            self.assertEqual(broken, [], f"{email}: {broken}")
            self.assertGreater(len(seen), 5)

    def test_menus_differ_by_role(self):
        for email, present, absent in [
            (STUDENT1, "My memberships", "Users"),
            (OFFICER1, "My clubs", "My memberships"),
            (ADMIN, "Categories", "My memberships"),
        ]:
            c = Client()
            self.login(email, c)
            page = self.text(c.get("/", follow=True))
            nav = page.split('aria-label="Main"')[1].split("</nav>")[0]
            self.assertIn(present, nav)
            self.assertNotIn(absent, nav)

    def test_placeholders_are_safe_and_role_checked(self):
        c = Client()
        self.login(STUDENT1, c)
        page = self.text(c.get("/events/"))
        self.assertIn("not available yet", page)
        self.assertEqual(c.get("/reports/").status_code, 403)
        self.assertEqual(c.get("/my/registrations/").status_code, 200)
        o = Client()
        self.login(OFFICER1, o)
        self.assertEqual(o.get("/my/registrations/").status_code, 403)
        self.assertEqual(o.get("/manage/events/1/registrations/").status_code, 200)
        self.assertEqual(o.get("/manage/events/999/registrations/").status_code, 404)

    def test_unknown_url_has_friendly_404(self):
        self.login(STUDENT1)
        response = self.client.get("/does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertIn("Page not found", self.text(response))
