"""Seeded HTTP checks shared by the final integration command."""
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.test import Client
from django.urls import reverse

BASELINE = {"users": 25, "categories": 15, "clubs": 20, "memberships": 40,
            "events": 20, "event_registrations": 40, "announcements": 20, "attendance": 30}
DEMO_PASSWORD = "Demo1234"

class Command(BaseCommand):
    help = "Legacy alias for verify_final; uses the final database contract."

    def require(self, condition, message):
        if not condition:
            raise CommandError(message)

    def handle(self, *args, **options):
        call_command("verify_final", stdout=self.stdout, stderr=self.stderr)

    def check_counts(self, db):

        from psycopg import sql
        tables = {r[0] for r in db.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public'")}
        self.require(tables == set(BASELINE), "Unexpected or missing project tables.")
        counts = {name: db.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(name))).fetchone()[0]
                  for name in BASELINE}
        self.require(counts == BASELINE, f"Incorrect counts: {counts}")
        self.stdout.write("Rows: " + ", ".join(f"{k}={v}" for k,v in counts.items()) + f"; total={sum(counts.values())}")

    def check_ui(self, db):
        def login(email, page):
            c=Client(enforce_csrf_checks=True)
            self.require(c.get("/login/").status_code==200, "Login screen failed.")
            r=c.post("/login/",{"email":email,"password":DEMO_PASSWORD,
                                 "csrfmiddlewaretoken":c.cookies["csrftoken"].value},follow=True)
            self.require(r.status_code==200 and r.redirect_chain and r.redirect_chain[-1][0]==reverse(page),
                         f"Login failed for {email}: HTTP {r.status_code}, redirects {r.redirect_chain}.")
            self.stdout.write(f"Seed login and role dashboard passed: {email}")
            return c
        def post(c, name, args=(), data=None, follow=False):
            fields = dict(data or {})
            fields["csrfmiddlewaretoken"]=c.cookies["csrftoken"].value
            return c.post(reverse(name,args=args),fields,follow=follow)
        admin=login("admin@example.com", "user_list")
        officer=login("officer1@example.com", "my_clubs")
        student=login("student1@example.com", "club_list")
        for c, pages in [(admin,["category_list","admin_club_list","membership_list"]),
                         (officer,["my_clubs","event_list"]),(student,["my_memberships","event_list"])]:
            for p in pages:self.require(c.get(reverse(p)).status_code==200,f"Page {p} failed.")
        self.require(student.get(reverse("user_list")).status_code==403,"Student may access admin.")


        sid,cid=6,5
        self.require(db.execute("SELECT count(*) FROM memberships WHERE user_id=%s AND club_id=%s",(sid,cid)).fetchone()[0]==0,"Demo pair already exists.")
        self.require(post(student,"membership_apply",[cid]).status_code==302,"Membership apply failed.")
        mid,status=db.execute("SELECT membership_id,status FROM memberships WHERE user_id=%s AND club_id=%s",(sid,cid)).fetchone()
        self.require(status=="pending","Pending membership did not persist.")
        self.require(post(officer,"manage_membership_decide",[cid,mid],{"status":"approved"}).status_code==302,"Approval failed.")
        self.require(db.execute("SELECT status FROM memberships WHERE membership_id=%s",(mid,)).fetchone()==("approved",),"Approval did not persist.")
        self.require(b"Approved" in student.get(reverse("my_memberships")).content,"Student cannot see approved status.")
        self.require(post(admin,"membership_delete",[mid]).status_code==302,"Membership delete failed.")
        self.require(db.execute("SELECT count(*) FROM memberships WHERE membership_id=%s",(mid,)).fetchone()==(0,),"Membership delete did not persist.")
        self.stdout.write("Seeded M:N HTTP workflow: student1 -> Music Club -> officer1 approval -> admin delete; independent SQL verified every write.")

        from secrets import token_urlsafe
        duplicate=post(admin,"user_create",data={"name":"Duplicate demo","email":"admin@example.com",
                 "password":token_urlsafe(24),"role":"student"})
        self.require(duplicate.status_code==200 and b"This email is already in use." in duplicate.content,
                     "Duplicate email did not return a readable error.")
        self.require(db.execute("SELECT count(*) FROM users WHERE email=%s",("admin@example.com",)).fetchone()==(1,),"Duplicate email saved.")
        self.stdout.write("Seeded admin duplicate-email HTTP test passed.")
