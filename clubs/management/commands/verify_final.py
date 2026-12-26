"""Run the final backend tests on one disposable PostgreSQL database."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import psycopg
from django.conf import settings
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import override_settings

from .verify_week5 import Command as SeedCommand


class Command(BaseCommand):
    help = "Build an empty *_test database as owner; test Django using the restricted app login."

    def handle(self, *args, **options):
        conf = settings.DATABASES["default"]
        if not conf["NAME"].endswith("_test"):
            raise CommandError("Use a new empty database ending in _test.")
        owner = os.getenv("TEST_DB_OWNER")
        if not owner or owner == conf["USER"]:
            raise CommandError("Set TEST_DB_OWNER and TEST_DB_OWNER_PASSWORD separately from DB_USER.")
        path = Path(settings.BASE_DIR, "database")
        files = ("schema.sql", "seed.sql", "views_procedures_triggers.sql", "indexes_and_rbac.sql")
        missing = [name for name in files if not (path / name).is_file()]
        if missing:
            raise CommandError("Missing Rohat's SQL files: " + ", ".join(missing))
        params = dict(dbname=conf["NAME"], host=conf["HOST"], port=conf["PORT"],
                      options="-c timezone=Europe/Istanbul", autocommit=True)
        with psycopg.connect(**params, user=owner, password=os.getenv("TEST_DB_OWNER_PASSWORD", "")) as db:
            if db.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public'").fetchall():
                raise CommandError("Test database is not empty. No tables have been changed.")
            self.stdout.write(db.execute("SELECT version()").fetchone()[0])

            def rebuild(seed=False):
                connection.close()
                for name in (files[0], *((files[1],) if seed else ()), *files[2:]):
                    db.execute((path / name).read_text(encoding="utf-8-sig"), prepare=False)

            # Django's file-session backend caches its directory for the process.
            with TemporaryDirectory(prefix="final-sessions-") as directory:
                with override_settings(ALLOWED_HOSTS=["testserver"], SESSION_FILE_PATH=directory, DEBUG=False):
                    rebuild()
                    call_command("verify_app_role", stdout=self.stdout)
                    self.run_regression()
                    rebuild(seed=True)
                    cache.clear()
                    checker = SeedCommand(stdout=self.stdout, stderr=self.stderr)
                    with psycopg.connect(**params, user=conf["USER"], password=conf["PASSWORD"]) as app:
                        checker.check_counts(app)
                        from django.contrib.auth.hashers import check_password
                        hashes = app.execute("SELECT password_hash FROM users").fetchall()
                        if not all(check_password("Demo1234", row[0]) for row in hashes):
                            raise CommandError("Seed password verification failed.")
                        self.stdout.write(f"All {len(hashes)} seed hashes verified.")
                        checker.check_ui(app)
                        checker.check_counts(app)
        self.stdout.write(self.style.SUCCESS("Final Sprint application checks passed."))

    def run_regression(self):
        from tests.integration import ScreenTests
        from tests.week3 import Week3Tests, LastPlaceTest
        from tests.week4 import Week4Tests, AttendanceRaceTest
        from tests.final_sprint import FinalSprintTests

        suite = unittest.defaultTestLoader.loadTestsFromTestCase(ScreenTests)
        for cls, prefix in ((Week3Tests, "test_week3_"), (Week4Tests, "test_week4_"),
                            (FinalSprintTests, "test_final_")):
            suite.addTests(cls(name) for name in unittest.defaultTestLoader.getTestCaseNames(cls)
                           if name.startswith(prefix))
        for cls in (LastPlaceTest, AttendanceRaceTest):
            suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
        self.stdout.write(f"Running {suite.countTestCases()} PostgreSQL checks.")
        result = unittest.TextTestRunner(stream=self.stdout, verbosity=2).run(suite)
        if not result.wasSuccessful():
            raise CommandError("Final regression failed; seeded tests not started.")
