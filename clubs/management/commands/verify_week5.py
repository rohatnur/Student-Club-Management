from django.core.management.base import CommandError
from django.test.utils import setup_test_environment, teardown_test_environment

from .verify_seeded_sprint1 import Command as SeedCommand


class Command(SeedCommand):
    help = "Check the seed, database rules and full three-role workflow on a new empty test database."

    def check_ui(self, db):
        super().check_ui(db)
        from tests.week5 import run_workflow

        # Keep the same temporary session directory as the seeded tests.
        setup_test_environment()
        try:
            run_workflow(self.stdout.write)
        except AssertionError as error:
            raise CommandError(str(error)) from error
        finally:
            teardown_test_environment()

        self.stdout.write(self.style.SUCCESS("Week 5 seeded workflow and report checks passed."))
