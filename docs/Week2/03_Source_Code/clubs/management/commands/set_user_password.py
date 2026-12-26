"""Local maintenance only: set a Django-compatible password on an existing user."""
from getpass import getpass

from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from clubs.models import User


class Command(BaseCommand):
    help = "Set the hashed password for an EXISTING demo/test user (local terminal only)."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, **options):
        matches = list(User.objects.filter(email__iexact=options["email"])[:2])
        if len(matches) != 1:
            raise CommandError("A unique matching user is required.")
        password = getpass("New password: ")
        if password != getpass("Repeat password: "):
            raise CommandError("Passwords do not match.")
        try:
            validate_password(password, matches[0])
        except ValidationError as error:
            raise CommandError("; ".join(error.messages)) from error
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=matches[0].pk)
            user.password_hash = make_password(password)
            user.save(update_fields=["password_hash"])
        self.stdout.write(self.style.SUCCESS("Password hash updated. Existing login sessions become invalid."))
