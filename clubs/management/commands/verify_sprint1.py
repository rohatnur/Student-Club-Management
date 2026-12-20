"""Build Rohat's schema and test on an explicitly empty *_test database."""
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
import unittest

import psycopg
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import Client, override_settings

from clubs.models import User, Category


class Command(BaseCommand):
    help = "Run integration tests against a fresh empty PostgreSQL database ending in _test."

    def handle(self, *args, **options):
        name = settings.DATABASES["default"]["NAME"]
        if not name.endswith("_test"):
            raise CommandError("For safety, DB_NAME must end in _test.")
        with connection.cursor() as cursor:
            cursor.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public'")
            if cursor.fetchall():
                raise CommandError("The test database must have no public tables. Create a separate empty database.")
            cursor.execute("SELECT version()")
            self.stdout.write(cursor.fetchone()[0])
            schema = Path(settings.BASE_DIR, "database", "schema.sql").read_text(encoding="utf-8")

            cursor.execute(schema)
        from tests.integration import ScreenTests

        with TemporaryDirectory(prefix="club-test-sessions-") as session_dir:
            with override_settings(ALLOWED_HOSTS=["testserver"], SESSION_FILE_PATH=session_dir, DEBUG=False):
                result = unittest.TextTestRunner(stream=self.stdout, verbosity=2).run(
                    unittest.defaultTestLoader.loadTestsFromTestCase(ScreenTests))
                if not result.wasSuccessful():
                    raise CommandError("Integration checks failed.")
                self.committed_round_trip()
        self.stdout.write(self.style.SUCCESS("All Sprint 1 checks and committed round-trip passed."))

    def committed_round_trip(self):


        password = token_urlsafe(24)
        admin = User.objects.create(name="Round Trip Admin", email="roundtrip@example.test",
                                    password_hash=make_password(password), role="admin")
        conf = settings.DATABASES["default"]
        client = Client()
        try:
            self.expect_redirect(client.post("/login/", {"email": admin.email, "password": password}), "/")
            self.expect_redirect(client.post("/admin/categories/new/", {"name": "Committed Round Trip"}), "/admin/categories/")
            with psycopg.connect(dbname=conf["NAME"], user=conf["USER"], password=conf["PASSWORD"],
                                 host=conf["HOST"], port=conf["PORT"], autocommit=True) as other:
                row = other.execute("SELECT category_id, name FROM categories WHERE name = %s",
                                    ["Committed Round Trip"]).fetchone()
                if not row:
                    raise CommandError("INSERT was not visible from the independent database connection.")
                pk, name = row
                self.stdout.write(f"Independent connection INSERT verified: id={pk}, name={name}")
                self.expect_redirect(client.post(f"/admin/categories/{pk}/update/", {"name": "Updated Round Trip"}), "/admin/categories/")
                if other.execute("SELECT name FROM categories WHERE category_id = %s", [pk]).fetchone() != ("Updated Round Trip",):
                    raise CommandError("UPDATE did not persist.")
                self.stdout.write(f"Independent connection UPDATE verified: id={pk}, name=Updated Round Trip")
                self.expect_redirect(client.post(f"/admin/categories/{pk}/delete/"), "/admin/categories/")
                if other.execute("SELECT COUNT(*) FROM categories WHERE category_id = %s", [pk]).fetchone()[0] != 0:
                    raise CommandError("DELETE did not persist.")
                self.stdout.write(f"Independent connection DELETE verified: id={pk}, row count=0")
        finally:
            Category.objects.filter(name__in=["Committed Round Trip", "Updated Round Trip"]).delete()
            User.objects.filter(pk=admin.pk).delete()

    @staticmethod
    def expect_redirect(response, location):
        if response.status_code != 302 or response.url != location:
            raise CommandError(f"Expected a successful redirect to {location}, got HTTP {response.status_code}.")
