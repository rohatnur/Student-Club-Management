"""Non-destructive check using the actual restricted runtime login."""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Verify that the configured application account is restricted and can read report views."

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT current_user, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls,
                  pg_has_role(current_user, 'club_app', 'USAGE'),
                  has_schema_privilege(current_user, 'public', 'CREATE'),
                  pg_has_role(current_user, (SELECT pg_get_userbyid(relowner) FROM pg_class
                    WHERE oid = 'public.events'::regclass), 'MEMBER'),
                  has_database_privilege(current_user, current_database(), 'CREATE')
                FROM pg_roles WHERE rolname = current_user
            """)
            name, superuser, createdb, createrole, replication, bypassrls, member, schema_create, owner, db_create = cursor.fetchone()
            if any((superuser, createdb, createrole, replication, bypassrls, schema_create, owner, db_create)) or not member:
                raise CommandError("Runtime account is not a restricted project application role.")
            cursor.execute("""
                SELECT has_table_privilege(current_user, 'public.events', 'SELECT'),
                    has_table_privilege(current_user, 'public.events', 'INSERT'),
                    has_table_privilege(current_user, 'public.events', 'UPDATE'),
                    has_table_privilege(current_user, 'public.events', 'DELETE'),
                    has_function_privilege(current_user,
                    'public.register_event(integer,integer)', 'EXECUTE')
            """)
            if not all(cursor.fetchone()):
                raise CommandError("Required application privileges are missing.")
            for view in ("report_club_members", "report_places_left", "report_student_attendance",
                         "report_club_activity", "report_attendance_rate"):
                # Fixed internal names, never user-supplied.
                from psycopg import sql
                cursor.execute(sql.SQL("SELECT COUNT(*) FROM public.{}").format(sql.Identifier(view)))
                self.stdout.write(f"{view}: {cursor.fetchone()[0]} rows readable")
        self.stdout.write(self.style.SUCCESS(f"Restricted application role verified: {name}"))
