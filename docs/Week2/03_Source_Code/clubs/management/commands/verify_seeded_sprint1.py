"""Build and verify Rohat's actual Week 2 SQL in an empty *_test database."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re

import psycopg
from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import Client, override_settings
from django.urls import reverse

BASELINE = {"users": 25, "categories": 15, "clubs": 20, "memberships": 40,
            "events": 20, "event_registrations": 40, "announcements": 20, "attendance": 30}
DEMO_PASSWORD = "Demo1234"

class Command(BaseCommand):
    help = "Verify the official seed, DB constraints and real seeded-account workflows."

    def require(self, condition, message):
        if not condition:
            raise CommandError(message)

    def handle(self, *args, **options):
        conf = settings.DATABASES["default"]
        self.require(conf["NAME"].endswith("_test"), "Use a fresh empty DB ending in _test.")
        path = Path(settings.BASE_DIR, "database")
        with connection.cursor() as cur:
            cur.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public'")
            self.require(not cur.fetchall(), "The test DB must be empty. No existing tables were changed.")
            cur.execute("SELECT version()")
            self.stdout.write(cur.fetchone()[0])
            cur.execute((path / "schema.sql").read_text(encoding="utf-8"))
            cur.execute((path / "seed.sql").read_text(encoding="utf-8"))
        with psycopg.connect(dbname=conf["NAME"], user=conf["USER"], password=conf["PASSWORD"],
                             host=conf["HOST"], port=conf["PORT"], autocommit=True) as db:
            self.check_counts(db)
            self.check_sql(db, path)
            users = db.execute("SELECT email,password_hash FROM users ORDER BY user_id").fetchall()
            self.require(all(check_password(DEMO_PASSWORD,h) for _,h in users), "Seed password verification failed.")
            self.stdout.write(f"All {len(users)} seed password hashes verified with Django.")
            with TemporaryDirectory(prefix="seeded-sprint1-") as session_path:
                with override_settings(ALLOWED_HOSTS=["testserver"], SESSION_FILE_PATH=session_path, DEBUG=False):
                    self.check_ui(db)
            self.check_counts(db)
        self.stdout.write(self.style.SUCCESS("Official schema + seed + DB rules + seeded HTTP workflows passed."))

    def check_counts(self, db):

        from psycopg import sql
        tables = {r[0] for r in db.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public'")}
        self.require(tables == set(BASELINE), "Unexpected or missing project tables.")
        counts = {name: db.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(name))).fetchone()[0]
                  for name in BASELINE}
        self.require(counts == BASELINE, f"Incorrect counts: {counts}")
        self.stdout.write("Rows: " + ", ".join(f"{k}={v}" for k,v in counts.items()) + f"; total={sum(counts.values())}")

    def check_sql(self, db, path):
        import sqlparse

        source = (path / "tests.sql").read_text(encoding="utf-8")
        sections = {
            int(number): body
            for number, body in re.findall(
                r"^--\s+(\d+)\. [^\n]*\n(.*?)(?=^--\s+\d+\. |\Z)",
                source, re.M | re.S
            )
        }
        self.require(set(sections) == set(range(1, 19)), "Expected SQL test sections 1-18.")

        def select_results(number):
            return [db.execute(statement).fetchall()
                    for statement in sqlparse.split(sections[number])]

        counts = select_results(1)
        self.require(counts == [[(count,)] for count in BASELINE.values()],
                     "Seed counts are incorrect.")
        capacities, confirmed = select_results(2)
        limits = {row[0]: row[2] for row in capacities}
        self.require(all(limits.get(event_id, -1) >= count
                         for event_id, count in confirmed),
                     "An event exceeds capacity.")
        self.require(all(not rows for rows in select_results(3) + select_results(4)),
                     "Invalid attendance or officer records found.")

        columns = db.execute(
            "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = 'public'"
        ).fetchone()[0]
        self.require(columns == 38, "Expected 38 columns.")
        constraints = dict(db.execute(
            "SELECT constraint_type, COUNT(*) FROM information_schema.table_constraints "
            "WHERE table_schema = 'public' "
            "AND constraint_type IN ('PRIMARY KEY', 'FOREIGN KEY', 'UNIQUE') "
            "GROUP BY constraint_type"
        ).fetchall())
        self.require(constraints == {"PRIMARY KEY": 8, "FOREIGN KEY": 9, "UNIQUE": 6},
                     "Unexpected constraints.")
        self.stdout.write("SQL sections 1-4 passed: counts, capacity, attendance and officer roles.")

        codes = ["23505", "23505", "23505", "23505", "23514", "23514",
                 "23514", "23503", "23503", "23514", "23514", "23514"]
        for number, code in enumerate(codes, start=5):
            statement = sections[number].split("BEGIN;", 1)[1].rsplit("ROLLBACK;", 1)[0].strip()
            self.require(len(sqlparse.split(statement)) == 1,
                         f"Test {number} must contain one operation.")
            try:
                with db.transaction():
                    db.execute(statement)
                    raise CommandError(f"SQL test {number} unexpectedly succeeded.")
            except psycopg.Error as exc:
                self.require(exc.sqlstate == code,
                             f"SQL test {number}: {exc.sqlstate}, expected {code}.")
            self.stdout.write(f"SQL test {number}: expected SQLSTATE {code} confirmed.")

        last = sections[17].split("BEGIN;", 1)[1].rsplit("ROLLBACK;", 1)[0]
        with db.transaction(force_rollback=True):
            outputs = []
            for statement in sqlparse.split(last):
                result = db.execute(statement)
                if result.description:
                    outputs.append(result.fetchall())
            self.require(len(outputs) == 3 and len(outputs[0]) == 1 and
                         len(outputs[1]) == 1 and outputs[2] == [],
                         "SQL test 17 CRUD failed.")
        self.stdout.write("SQL test 17: create/read/update/delete passed and rolled back.")
        last = sections[18].split("BEGIN;", 1)[1].rsplit("ROLLBACK;", 1)[0]
        with db.transaction(force_rollback=True):
            outputs = []
            for statement in sqlparse.split(last):
                result = db.execute(statement)
                if result.description:
                    outputs.append(result.fetchall())
            self.require(len(outputs) == 2 and all(len(rows) == 1 for rows in outputs),
                         "SQL test 18 must show one event before and after cancellation.")
            before, after = outputs[0][0], outputs[1][0]
            self.require(before[:2] == after[:2] and after[2:] ==
                         (before[2] - 1, before[3] + 1, before[4] + 1),
                         "Cancellation did not free exactly one place.")
        self.stdout.write("SQL test 18: cancellation freed one place and rolled back.")


    def check_ui(self, db):
        def login(email, page):
            c=Client(enforce_csrf_checks=True)
            self.require(c.get("/login/").status_code==200, "Login screen failed.")
            r=c.post("/login/",{"email":email,"password":DEMO_PASSWORD,
                                 "csrfmiddlewaretoken":c.cookies["csrftoken"].value},follow=True)
            self.require(r.status_code==200 and r.redirect_chain[-1][0]==reverse(page), f"Login failed for {email}.")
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
