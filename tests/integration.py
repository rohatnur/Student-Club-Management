"""Real PostgreSQL integration tests of the connected templates."""
import unittest
from datetime import timedelta
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.db import connection, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from clubs.models import User,Category,Club,Membership,Event,EventRegistration,Announcement,Attendance

PASSWORD="Demo-only!Test2026"
HASH=make_password(PASSWORD)

class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.atomic=transaction.atomic();self.atomic.__enter__();self.addCleanup(self.rollback)
        cache.clear()
        self.admin=self.person("admin");self.officer=self.person("officer")
        self.student=self.person("student");self.other=self.person("other")
        self.cat=Category.objects.create(name="Technology")
        self.club=Club.objects.create(category=self.cat,name="Software Club")
        self.outside=Club.objects.create(category=self.cat,name="Outside Club")
        Membership.objects.create(user=self.officer,club=self.club,status="approved",membership_role="officer")
        self.event=self.make_event(self.club);self.client=Client()
    def rollback(self):
        transaction.set_rollback(True);self.atomic.__exit__(None,None,None)
    def person(self,name):
        return User.objects.create(name=name.title(),email=name+"@test.example",role=name if name in ("admin","officer") else "student",password_hash=HASH)
    def make_event(self,club,past=False,capacity=2):
        now=timezone.now()+timedelta(days=-2 if past else 2)
        return Event.objects.create(club=club,title="Python Workshop",start_at=now,end_at=now+timedelta(hours=2),capacity=capacity)
    def login(self,user):
        self.client=Client();self.assertEqual(self.client.post("/login/",{"email":user.email,"password":PASSWORD}).status_code,302)
    def post(self,name,args=(),data=None,follow=False):
        return self.client.post(reverse(name,args=args),data or {},follow=follow)
    def get(self,name,args=(),data=None):
        return self.client.get(reverse(name,args=args),data or {})
    def ok(self,r):
        self.assertEqual(r.status_code,200,r.content[:500])
    def contains(self,r,text):
        self.ok(r);self.assertIn(text,r.content.decode())
    def redirect_ok(self,r):
        self.assertEqual(r.status_code,302,r.content[:500])
    def event_data(self,capacity=10):
        e=self.event
        return {"title":"New Tutorial","start_at":e.start_at.strftime("%Y-%m-%dT%H:%M"),"end_at":e.end_at.strftime("%Y-%m-%dT%H:%M"),"capacity":capacity}

    def test_schema(self):
        with connection.cursor() as c:
            c.execute("SELECT table_name,count(*) FROM information_schema.columns WHERE table_schema='public' AND table_name IN (SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public') GROUP BY table_name")
            self.assertEqual(dict(c.fetchall()),{"users":5,"categories":2,"clubs":5,"memberships":6,"events":7,"event_registrations":5,"announcements":6,"attendance":3})
    def test_login_logout_hash(self):
        self.assertEqual(self.get("profile").status_code,302)
        self.contains(self.post("login",data={"email":self.student.email,"password":"bad"}),"Incorrect email or password")
        self.login(self.student);self.assertNotIn(self.student.password_hash,self.get("profile").content.decode())
        self.assertEqual(self.get("logout").status_code,405);self.redirect_ok(self.post("logout"))
        self.assertEqual(self.get("profile").status_code,302)
    def test_csrf(self):
        c=Client(enforce_csrf_checks=True);c.get("/login/")
        self.assertEqual(c.post("/login/",{"email":self.admin.email,"password":PASSWORD}).status_code,403)
        self.assertEqual(c.post("/login/",{"email":self.admin.email,"password":PASSWORD,"csrfmiddlewaretoken":c.cookies["csrftoken"].value}).status_code,302)
        self.assertEqual(c.post(reverse("category_create"),{"name":"No token"}).status_code,403)
    def test_user_crud_unique(self):
        self.login(self.admin);data={"name":"New Student","email":"new@test.example","role":"student","password":PASSWORD}
        self.redirect_ok(self.post("user_create",data=data));u=User.objects.get(email=data["email"])
        self.assertTrue(check_password(PASSWORD,u.password_hash));self.contains(self.post("user_create",data=data),"This email is already in use")
        self.contains(self.get("user_list"),"New Student");data.update(name="Updated Student",password="")
        self.redirect_ok(self.post("user_edit",[u.pk],data));u.refresh_from_db();self.assertEqual(u.name,"Updated Student")
        self.assertEqual(self.get("user_delete",[u.pk]).status_code,405);self.redirect_ok(self.post("user_delete",[u.pk]))
        self.assertFalse(User.objects.filter(pk=u.pk).exists())
    def test_category_crud_injection_fk(self):
        self.login(self.admin);value="Arts'); DROP TABLE clubs; --"
        self.redirect_ok(self.post("category_create",data={"name":value}));c=Category.objects.get(name=value)
        self.contains(self.get("category_list"),"DROP TABLE clubs")
        self.redirect_ok(self.post("category_update",[c.pk],{"name":"Culture"}));c.refresh_from_db();self.assertEqual(c.name,"Culture")
        self.redirect_ok(self.post("category_delete",[c.pk]));self.assertFalse(Category.objects.filter(pk=c.pk).exists())
        self.contains(self.post("category_delete",[self.cat.pk],follow=True),"related records exist")
    def test_club_crud(self):
        self.login(self.admin);data={"name":"Chess Club","category_id":self.cat.pk,"description":"Practice","status":"active"}
        self.redirect_ok(self.post("admin_club_create",data=data));obj=Club.objects.get(name=data["name"])
        self.contains(self.get("admin_club_list"),data["name"]);data["status"]="inactive"
        self.redirect_ok(self.post("admin_club_edit",[obj.pk],data));obj.refresh_from_db();self.assertEqual(obj.status,"inactive")
        self.redirect_ok(self.post("admin_club_delete",[obj.pk]));self.assertFalse(Club.objects.filter(pk=obj.pk).exists())
    def test_admin_membership_crud(self):
        self.login(self.admin);data={"user_id":self.student.pk,"club_id":self.club.pk,"membership_role":"member","status":"pending"}
        self.redirect_ok(self.post("membership_create",data=data));m=Membership.objects.get(user=self.student,club=self.club)
        self.contains(self.post("membership_create",data=data,follow=True),"already has a membership")
        self.redirect_ok(self.post("membership_update",[m.pk],{"membership_role":"member","status":"approved"}));m.refresh_from_db();self.assertEqual(m.status,"approved")
        self.contains(self.post("membership_update",[m.pk],{"membership_role":"officer","status":"approved"},follow=True),"Club Officer role")
        self.redirect_ok(self.post("membership_delete",[m.pk]));self.assertFalse(Membership.objects.filter(pk=m.pk).exists())
    def test_membership_application_scope(self):
        self.login(self.student);self.redirect_ok(self.post("membership_apply",[self.club.pk]));m=Membership.objects.get(user=self.student,club=self.club)
        self.redirect_ok(self.post("membership_apply",[self.club.pk]));self.assertEqual(Membership.objects.filter(user=self.student,club=self.club).count(),1)
        self.redirect_ok(self.post("membership_withdraw",[m.pk]));m.refresh_from_db();self.assertEqual(m.status,"withdrawn")
        self.redirect_ok(self.post("membership_apply",[self.club.pk]));m.refresh_from_db();self.assertEqual(m.status,"pending")
        self.login(self.other);self.redirect_ok(self.post("membership_withdraw",[m.pk]));m.refresh_from_db();self.assertEqual(m.status,"pending")
        self.login(self.officer);self.redirect_ok(self.post("manage_membership_decide",[self.club.pk,m.pk],{"status":"approved"}));m.refresh_from_db();self.assertEqual(m.status,"approved")
        self.assertEqual(self.get("manage_members",[self.outside.pk]).status_code,404)
    def test_event_crud_db_checks(self):
        self.login(self.officer);data=self.event_data(-1)
        self.contains(self.post("manage_event_create",[self.club.pk],data),"Capacity must be greater than zero")
        data=self.event_data();invalid=data.copy();invalid["end_at"]=invalid["start_at"]
        self.contains(self.post("manage_event_create",[self.club.pk],invalid),"End time must be after start time")
        self.redirect_ok(self.post("manage_event_create",[self.club.pk],data));obj=Event.objects.get(title=data["title"])
        self.contains(self.get("manage_events",[self.club.pk]),data["title"]);data["title"]="Updated Tutorial"
        self.redirect_ok(self.post("manage_event_edit",[self.club.pk,obj.pk],data));obj.refresh_from_db();self.assertEqual(obj.title,"Updated Tutorial")
        self.redirect_ok(self.post("manage_event_delete",[self.club.pk,obj.pk]));self.assertFalse(Event.objects.filter(pk=obj.pk).exists())
    def test_profile_password(self):
        self.login(self.student);old=Client();old.cookies.update(self.client.cookies)
        self.contains(self.post("profile",data={"name":"Changed","email":self.student.email,"current_password":"bad"},follow=True),"Enter your current password")
        self.redirect_ok(self.post("profile",data={"name":"Changed","email":self.student.email,"current_password":PASSWORD,"role":"admin"}))
        self.student.refresh_from_db();self.assertEqual(self.student.role,"student");self.assertEqual(self.student.name,"Changed")
        self.contains(self.post("password_change",data={"current_password":PASSWORD,"new_password":"Different!2027","confirm_password":"Mismatch"},follow=True),"must match")
        self.redirect_ok(self.post("password_change",data={"current_password":PASSWORD,"new_password":"Different!2027","confirm_password":"Different!2027"}))
        self.student.refresh_from_db();self.assertTrue(check_password("Different!2027",self.student.password_hash));self.assertEqual(old.get("/profile/").status_code,302)
    def test_forbidden(self):
        self.login(self.student);self.assertEqual(self.get("user_list").status_code,403)
        self.assertEqual(self.post("manage_event_create",[self.club.pk],self.event_data()).status_code,403)
        self.login(self.officer);self.assertEqual(self.get("manage_events",[self.outside.pk]).status_code,404)
        self.assertEqual(self.post("admin_club_delete",[self.outside.pk]).status_code,403)
        self.login(self.admin);self.assertEqual(self.post("user_delete",[self.admin.pk]).status_code,403)
    def test_week2_navigation_and_scope(self):
        for account, pages in (
            (self.admin, [("user_list",[]),("category_list",[]),("admin_club_list",[]),("membership_list",[]),("manage_events",[self.club.pk]),("user_create",[]),("admin_club_create",[]),("manage_event_create",[self.club.pk]),("manage_event_edit",[self.club.pk,self.event.pk]),("manage_members",[self.club.pk]),("manage_club_edit",[self.club.pk])]),
            (self.officer, [("my_clubs",[]),("manage_events",[self.club.pk]),("manage_event_create",[self.club.pk]),("manage_event_edit",[self.club.pk,self.event.pk]),("manage_members",[self.club.pk]),("manage_club_edit",[self.club.pk])]),
            (self.student, [("my_memberships",[])]),
        ):
            self.login(account)
            for name,args in pages+[("club_list",[]),("club_detail",[self.club.pk]),("event_list",[]),("event_detail",[self.event.pk]),("profile",[])]:
                self.ok(self.get(name,args))
            for url in ("/reports/memberships/", "/announcements/"):
                self.assertEqual(self.client.get(url).status_code,404)

    def test_seeded_event_capacity_and_delete_guard(self):
        for u in (self.student,self.other):
            EventRegistration.objects.create(event=self.event,user=u,status="confirmed")
        self.login(self.officer)
        self.contains(self.post("manage_event_edit",[self.club.pk,self.event.pk],self.event_data(1)),"Capacity cannot be lower")
        self.contains(self.post("manage_event_delete",[self.club.pk,self.event.pk],follow=True),"related records exist")

    def test_latest_yasemin_frontend(self):
        """Check the new navigation, real schema fields, and every linked page."""
        from html.parser import HTMLParser
        from urllib.parse import urlsplit
        from django.contrib.staticfiles import finders
        from django.urls import resolve
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.hrefs=set()
                self.actions=set()
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=="a" and a.get("href","").startswith("/"):
                    self.hrefs.add(urlsplit(a["href"]).path)
                if tag=="form" and a.get("action","").startswith("/"):
                    self.actions.add(urlsplit(a["action"]).path)
        for asset in ("ui/css/main.css","ui/js/ui.js"):
            self.assertTrue(finders.find(asset), asset)
        for account in (self.admin,self.officer,self.student):
            self.login(account)
            root=self.get("home")
            page=root.url
            seen=set()
            pending=[page]
            while pending:
                page=pending.pop()
                if page in seen: continue
                seen.add(page)
                response=self.client.get(page, follow=True)
                self.assertEqual(response.status_code,200,f"{account.role} -> {page}: {response.status_code}")
                self.assertFalse(any(url=="/login/" for url,_ in response.redirect_chain), f"Unexpected login redirect: {page}")
                html=response.content.decode()
                self.assertIn("ui/css/main.css",html)
                self.assertIn("Student Club Management",html)
                self.assertNotIn("MockBackend",html)
                self.assertNotIn(self.admin.password_hash,html)
                parser=Links();parser.feed(html)
                for dest in parser.actions:
                    resolve(dest)
                pending.extend(parser.hrefs-seen)
                self.assertLess(len(seen),100)
            if account.role=="student":
                self.assertIn(reverse("my_memberships"),seen)
                self.assertNotIn(reverse("manage_event_index"),seen)
                self.assertEqual(self.get("manage_event_index").status_code,403)
            else:
                self.assertIn(reverse("manage_event_index"),seen)
                resp=self.get("manage_event_index")
                self.contains(resp,"Software Club")
                if account.role=="officer":
                    self.assertNotIn("Outside Club",resp.content.decode())
                else:
                    self.assertIn("Outside Club",resp.content.decode())
                    html=self.get("user_create").content.decode()
                    self.assertIn('name="name"',html)
                    self.assertIn('minlength="10"',html)
                html=self.get("manage_event_create",[self.club.pk]).content.decode()
                self.assertIn('name="start_at"',html)
                self.assertIn('name="end_at"',html)
                for field in ("location", "tags", "requirements"):
                    self.assertIn(f'name="{field}"', html)
        self.login(self.student)
        self.redirect_ok(self.post("membership_apply",[self.club.pk]))
        self.contains(self.get("club_list"),"Pending")

    def test_user_name_validation_create_edit(self):
        self.login(self.admin)
        data = {"name": "Çağla Öztürk", "email": "name-rule@test.example",
                "role": "student", "password": PASSWORD}
        for invalid in ("O'Connor", "O’Connor", 'Arda"Çelik', "Arda42", "Arda; DROP", "Arda\tÇelik", "Arda<Çelik"):
            self.contains(self.post("user_create", data={**data, "name": invalid}),
                          "Full name must contain only letters and spaces.")
            self.assertFalse(User.objects.filter(email=data["email"]).exists())
        self.redirect_ok(self.post("user_create", data=data))
        user = User.objects.get(email=data["email"])
        self.assertEqual(user.name, "Çağla Öztürk")
        self.contains(self.post("user_edit", [user.pk], {**data, "name": "Arda'Çelik", "password": ""}),
                      "Full name must contain only letters and spaces.")
        user.refresh_from_db()
        self.assertEqual(user.name, "Çağla Öztürk")
        self.redirect_ok(self.post("user_edit", [user.pk], {**data, "name": "İpek Yılmaz", "password": ""}))
        user.refresh_from_db()
        self.assertEqual(user.name, "İpek Yılmaz")

    def test_profile_name_and_overposted_identity(self):
        self.login(self.student)
        original_name = self.student.name
        data = {"name": "Ali'Veli", "email": self.student.email, "current_password": PASSWORD}
        self.contains(self.post("profile", data=data), "Full name must contain only letters and spaces.")
        self.student.refresh_from_db()
        self.assertEqual(self.student.name, original_name)
        other_name = self.other.name
        self.redirect_ok(self.post("profile", data={**data, "name": "Şule Çelik",
                         "role": "admin", "user_id": self.other.pk, "password_hash": "forged"}))
        self.student.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual((self.student.name, self.student.role, self.student.password_hash),
                         ("Şule Çelik", "student", HASH))
        self.assertEqual(self.other.name, other_name)

    def test_admin_routes_deny_non_admins(self):
        membership = Membership.objects.create(user=self.other, club=self.outside)
        protected = [
            ("user_list", []), ("user_create", []), ("user_edit", [self.other.pk]),
            ("user_delete", [self.other.pk]), ("category_list", []), ("category_create", []),
            ("category_update", [self.cat.pk]), ("category_delete", [self.cat.pk]),
            ("admin_club_list", []), ("admin_club_create", []),
            ("admin_club_edit", [self.outside.pk]), ("admin_club_delete", [self.outside.pk]),
            ("membership_list", []), ("membership_create", []),
            ("membership_update", [membership.pk]), ("membership_delete", [membership.pk]),
        ]
        for actor in (self.student, self.officer):
            self.login(actor)
            for name, args in protected:
                with self.subTest(role=actor.role, route=name):
                    self.assertEqual(self.get(name, args).status_code, 403)
                    self.assertEqual(self.post(name, args, {"role": "admin", "name": "Forged"}).status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.other.pk).exists())
        self.assertTrue(Club.objects.filter(pk=self.outside.pk).exists())
        self.cat.refresh_from_db()
        self.assertEqual(self.cat.name, "Technology")
        membership.refresh_from_db()
        self.assertEqual((membership.user_id, membership.club_id, membership.status),
                         (self.other.pk, self.outside.pk, "pending"))

    def test_officer_scope_and_overposted_fields(self):
        outside_event = self.make_event(self.outside)
        outside_member = Membership.objects.create(user=self.other, club=self.outside)
        self.login(self.officer)
        self.assertEqual(self.get("manage_club_edit", [self.outside.pk]).status_code, 404)
        self.assertEqual(self.post("manage_club_edit", [self.outside.pk], {"name": "Forged"}).status_code, 404)
        self.assertEqual(self.post("manage_event_create", [self.outside.pk], self.event_data()).status_code, 404)
        self.assertEqual(self.post("manage_event_edit", [self.club.pk, outside_event.pk], self.event_data()).status_code, 404)
        self.assertEqual(self.post("manage_event_delete", [self.club.pk, outside_event.pk]).status_code, 404)
        self.assertEqual(self.post("manage_membership_decide", [self.club.pk, outside_member.pk], {"status": "approved"}).status_code, 404)
        original_category = self.club.category_id
        other_category = Category.objects.create(name="Other Category")
        self.redirect_ok(self.post("manage_club_edit", [self.club.pk],
                       {"name": self.club.name, "description": "Allowed edit", "category": other_category.pk,
                        "category_id": other_category.pk, "status": "inactive"}))
        self.club.refresh_from_db()
        self.assertEqual((self.club.description, self.club.category_id, self.club.status),
                         ("Allowed edit", original_category, "active"))
        self.redirect_ok(self.post("manage_event_create", [self.club.pk],
                        {**self.event_data(), "club": self.outside.pk, "club_id": self.outside.pk}))
        self.assertEqual(Event.objects.get(title="New Tutorial").club_id, self.club.pk)
        outside_member.refresh_from_db()
        self.assertEqual(outside_member.status, "pending")
        self.assertTrue(Event.objects.filter(pk=outside_event.pk).exists())
        # Revoking approval takes effect on the next request, even for an existing session.
        Membership.objects.filter(user=self.officer, club=self.club).update(status="rejected")
        self.assertEqual(self.get("manage_events", [self.club.pk]).status_code, 404)
        self.assertEqual(self.post("manage_event_create", [self.club.pk], self.event_data()).status_code, 404)

    def test_role_and_membership_tampering(self):
        self.login(self.student)
        self.redirect_ok(self.post("membership_apply", [self.club.pk],
                        {"user_id": self.other.pk, "membership_role": "officer", "status": "approved"}))
        member = Membership.objects.get(user=self.student, club=self.club)
        self.assertEqual((member.membership_role, member.status), ("member", "pending"))
        self.assertFalse(Membership.objects.filter(user=self.other, club=self.club).exists())
        self.assertEqual(self.post("manage_membership_decide", [self.club.pk, member.pk], {"status": "approved"}).status_code, 403)
        self.login(self.admin)
        self.contains(self.post("user_edit", [self.admin.pk], {"name": self.admin.name,
                     "email": self.admin.email, "password": "", "role": "student"}),
                     "You cannot change your own role here.")
        self.contains(self.post("user_edit", [self.officer.pk], {"name": self.officer.name,
                     "email": self.officer.email, "password": "", "role": "student"}),
                     "Remove this user&#x27;s officer assignments")
        self.redirect_ok(self.post("membership_update", [member.pk], {"user_id": self.other.pk,
                        "club_id": self.outside.pk, "membership_role": "member", "status": "approved"}))
        member.refresh_from_db()
        self.assertEqual((member.user_id, member.club_id, member.status),
                         (self.student.pk, self.club.pk, "approved"))
        self.admin.refresh_from_db()
        self.officer.refresh_from_db()
        self.assertEqual((self.admin.role, self.officer.role), ("admin", "officer"))

