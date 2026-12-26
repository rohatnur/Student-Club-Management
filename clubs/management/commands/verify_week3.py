"""Run Week 3 tests only on a new, empty PostgreSQL *_test database."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import override_settings


class Command(BaseCommand):
    help = "Build the existing schema, run Week 3 HTTP tests and the last-place concurrency test."

    def handle(self, *args, **options):
        if not settings.DATABASES["default"]["NAME"].endswith("_test"):
            raise CommandError("Use a separate empty database ending in _test.")
        with connection.cursor() as cursor:
            cursor.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public'")
            if cursor.fetchall():
                raise CommandError("Database is not empty. No existing tables were changed.")
            cursor.execute("SELECT version()")
            self.stdout.write(cursor.fetchone()[0])
            cursor.execute(Path(settings.BASE_DIR, "database", "schema.sql").read_text(encoding="utf-8"))
        from tests.week3 import Week3Tests, LastPlaceTest
        suite = unittest.TestSuite(Week3Tests(name) for name in
                                   unittest.defaultTestLoader.getTestCaseNames(Week3Tests)
                                   if name.startswith("test_week3_"))
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(LastPlaceTest))
        with TemporaryDirectory(prefix="week3-sessions-") as session_dir:
            with override_settings(ALLOWED_HOSTS=["testserver"], SESSION_FILE_PATH=session_dir, DEBUG=False):
                result = unittest.TextTestRunner(stream=self.stdout, verbosity=2).run(suite)
        if not result.wasSuccessful():
            raise CommandError("Week 3 checks failed.")
        self.stdout.write(self.style.SUCCESS("Week 3 checks passed."))
