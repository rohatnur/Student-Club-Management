"""Five proposal reports using the existing PostgreSQL tables through Django ORM."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, F, Q, Value
from django.db.models.functions import NullIf
from django.utils import timezone

from .access import assigned_club_ids
from .models import Club, Event, User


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


def build_reports(user, start_date, end_date, category=None):
    """Date filters are inclusive calendar dates; category applies only to R01."""
    start = datetime.combine(start_date, time.min)
    stop = datetime.combine(end_date + timedelta(days=1), time.min)
    clubs = scoped_clubs(user)
    events = Event.objects.filter(club__in=clubs)
    period = Q(eventregistration__event__start_at__gte=start,
               eventregistration__event__start_at__lt=stop,
               eventregistration__event__club__in=clubs,
               eventregistration__status="confirmed")

    # R01: retain clubs that have zero approved memberships.
    member_clubs = clubs.filter(category=category) if category else clubs
    r01 = member_clubs.annotate(
        club=F("name"), category_name=F("category__name"),
        members=Count("membership", filter=Q(membership__status="approved")),
    ).values("club_id", "club", "category_id", "category_name", "members").order_by("club_id")

    # R02: upcoming scoped events; only confirmed registrations occupy seats.
    r02 = events.filter(start_at__gt=timezone.now()).annotate(
        club_name=F("club__name"),
        confirmed=Count("eventregistration", filter=Q(eventregistration__status="confirmed")),
    ).annotate(places_left=F("capacity") - F("confirmed")).values(
        "event_id", "club_id", "club_name", "title", "start_at", "capacity", "confirmed", "places_left"
    ).order_by("event_id")

    # R03: only students with a confirmed registration in the selected
    # period and club scope. A registration without attendance counts as zero.
    r03 = User.objects.filter(period, role="student").annotate(
        attended_events=Count("eventregistration__attendance"),
    ).values("user_id", "name", "attended_events").order_by("user_id")

    # R04: keep zero-event clubs; sort by event count descending.
    r04 = clubs.annotate(
        club=F("name"),
        event_count=Count("event", filter=Q(event__start_at__gte=start, event__start_at__lt=stop)),
    ).values("club_id", "club", "event_count").order_by("-event_count", "club_id")

    # R05: use the same numeric division and NULLIF as Rohat's SQL.
    # Round only for display, not for calculation or comparison.
    r05 = events.annotate(
        club_name=F("club__name"),
        confirmed=Count("eventregistration", filter=Q(eventregistration__status="confirmed")),
        attended=Count("eventregistration__attendance", filter=Q(eventregistration__status="confirmed")),
    ).annotate(
        attendance_rate=Value(Decimal("100.0"), output_field=DecimalField())
        * F("attended") / NullIf(F("confirmed"), Value(0)),
    ).values("event_id", "club_id", "club_name", "title", "start_at",
             "confirmed", "attended", "attendance_rate").order_by("event_id")
    return {"r01": list(r01), "r02": list(r02), "r03": list(r03),
            "r04": list(r04), "r05": list(r05)}
