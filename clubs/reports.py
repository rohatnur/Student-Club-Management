"""Five PostgreSQL reporting views with server-side permission and date filters."""
from datetime import date, timedelta

from django.db import connection
from django.utils import timezone

from .access import assigned_club_ids
from .models import Club


def report_defaults():
    """A shared default date range: current academic semester (Sep-Jan / Feb-Aug)."""
    today = timezone.now().date()
    if today.month >= 9:
        start, next_term = date(today.year, 9, 1), date(today.year + 1, 2, 1)
    elif today.month >= 2:
        start, next_term = date(today.year, 2, 1), date(today.year, 9, 1)
    else:
        start, next_term = date(today.year - 1, 9, 1), date(today.year, 2, 1)
    return {"start_date": start, "end_date": next_term - timedelta(days=1)}


def scoped_clubs(user):
    if user.role == "admin":
        return Club.objects.all()
    if user.role == "officer":
        return Club.objects.filter(pk__in=assigned_club_ids(user))
    return Club.objects.none()


def rows(query, params):
    with connection.cursor() as cursor:
        cursor.execute(query, params)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def build_reports(user, start_date, end_date, category=None):
    # Filter by assigned clubs before aggregating. No posted club ID is trusted.
    ids = list(scoped_clubs(user).values_list("club_id", flat=True))
    category_id = category.pk if category else None
    return {
        "r01": rows("""
            SELECT club_id, club, category AS category_name, approved_members AS members, category_id
            FROM public.report_club_members WHERE club_id = ANY(%s::int[])
              AND (%s::int IS NULL OR category_id = %s::int) ORDER BY club_id
        """, [ids, category_id, category_id]),
        "r02": rows("""
            SELECT event_id, club_id, club AS club_name, title, start_at, capacity, confirmed, places_left
            FROM public.report_places_left WHERE club_id = ANY(%s::int[]) ORDER BY event_id
        """, [ids]),
        "r03": rows("""
            SELECT user_id, name, SUM(attended)::bigint AS attended_events
            FROM public.report_student_attendance WHERE club_id = ANY(%s::int[])
              AND event_date BETWEEN %s AND %s GROUP BY user_id, name ORDER BY user_id
        """, [ids, start_date, end_date]),
        "r04": rows("""
            SELECT club_id, club,
                COALESCE(SUM(total_events) FILTER (WHERE event_date BETWEEN %s AND %s), 0)::bigint AS event_count
            FROM public.report_club_activity WHERE club_id = ANY(%s::int[])
            GROUP BY club_id, club ORDER BY event_count DESC, club_id
        """, [start_date, end_date, ids]),
        "r05": rows("""
            SELECT event_id, club_id, club_name, title, start_at, confirmed, attended, attendance_rate
            FROM public.report_attendance_rate WHERE club_id = ANY(%s::int[]) ORDER BY event_id
        """, [ids]),
    }
