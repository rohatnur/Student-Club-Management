"""Show the configured PostgreSQL target and the actual server identity."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, DatabaseError


class Command(BaseCommand):
    help = "Check the real PostgreSQL connection without showing credentials."

    def handle(self, *args, **options):
        config = settings.DATABASES["default"]
        self.stdout.write(f"Configured DB_HOST: {config['HOST']}")
        self.stdout.write(f"Configured DB_PORT: {config['PORT']}")
        self.stdout.write(f"Configured DB_NAME: {config['NAME']}")
        self.stdout.write(f"Configured DB_USER: {config['USER']}")
        self.stdout.write("DB_PASSWORD: not displayed")
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT current_database(), current_user, "
                    "inet_server_addr()::text, inet_server_port()"
                )
                database, user, host, port = cursor.fetchone()
        except DatabaseError as exc:
            raise CommandError("Connection failed. Check PostgreSQL and your local .env.") from exc

        self.stdout.write(f"Actual current_database(): {database}")
        self.stdout.write(f"Actual current_user: {user}")
        self.stdout.write(f"Actual server address: {host or '(local socket)'}")
        self.stdout.write(f"Actual server port: {port or '(local socket)'}")
        if database != config["NAME"]:
            raise CommandError("The connected database does not match DB_NAME.")
        self.stdout.write(self.style.SUCCESS("Database connection verified: DB_NAME matches current_database()."))
