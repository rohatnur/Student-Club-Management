from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Legacy alias for verify_final. Use the single final integration test."

    def handle(self, *args, **options):
        call_command("verify_final", stdout=self.stdout, stderr=self.stderr)
