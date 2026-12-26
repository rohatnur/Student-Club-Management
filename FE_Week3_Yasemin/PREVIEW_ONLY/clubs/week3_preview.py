"""PREVIEW ONLY. A small stand-in for BE-08/09/10 that follows the URL names and context names of
04_Frontend_Reference, so the Week 3 templates can be run and tested before Berra's views are merged.
Berra's real views replace this file. Do not merge it into the team branch."""
from django import forms
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .access import require_roles
from .models import Announcement, Attendance, Club, Event, EventRegistration, Membership, User
from .screens import (MANAGERS, club_rows, club_scope, decorate_event, error_text, event_in_club,
                      event_rows)


# ---------- helpers ----------
def student_event(e, reg):
    now = timezone.now()
    e.confirmed, e.cancelled, e.attended = e.confirmed_count, e.cancelled_count, e.attended_count
    e.own_registration = reg
    e.can_register = e.start_at > now and e.places_left > 0 and (reg is None or reg.status == "cancelled")
    e.can_cancel = bool(reg) and reg.status == "confirmed" and e.start_at > now
    return e


def reg_map(user):
    return {r.event_id: r for r in EventRegistration.objects.filter(user=user)}


def has_attendance(reg):
    return Attendance.objects.filter(registration=reg).exists()


def confirmed_total(event_id):
    return EventRegistration.objects.filter(event_id=event_id, status="confirmed").count()


def back(request, default, *args):
    if request.POST.get("next") == "registrations":
        return redirect("my_registrations")
    return redirect(default, *args)


# ---------- student ----------
@require_roles()
def event_list(request):
    regs = reg_map(request.current_user)
    events = [student_event(decorate_event(e), regs.get(e.pk)) for e in
              event_rows(Event.objects.filter(club__status="active", start_at__gt=timezone.now()))]
    return render(request, "student/event_list.html", {"events": events})


@require_roles()
def event_detail(request, event_id):
    e = decorate_event(get_object_or_404(event_rows(Event.objects.filter(club__status="active")), pk=event_id))
    reg = EventRegistration.objects.filter(user=request.current_user, event_id=event_id).first()
    student_event(e, reg)
    if reg:
        reg.attended = has_attendance(reg)
    return render(request, "student/event_detail.html", {"event": e, "registration": reg})


@require_roles()
def club_detail(request, club_id):
    from django.http import Http404
    club = get_object_or_404(club_rows(Club.objects.all()), pk=club_id)
    membership = Membership.objects.filter(club=club, user=request.current_user).first() if request.current_user.role == "student" else None
    if club.status != "active" and not membership:
        raise Http404()
    items = Announcement.objects.filter(club=club).annotate(author_name=F("author__name")).order_by("-published_at", "-announcement_id")
    return render(request, "student/club_detail.html", {"club": club, "membership": membership, "announcements": items})


@require_roles("student")
@require_POST
def event_register(request, event_id):
    try:
        with transaction.atomic():
            event = get_object_or_404(Event.objects.select_for_update(of=("self",)).select_related("club"), pk=event_id, club__status="active")
            reg = EventRegistration.objects.select_for_update().filter(user=request.current_user, event=event).first()
            if event.start_at <= timezone.now():
                messages.error(request, "Registration is closed because this event has started.")
            elif reg and reg.status == "confirmed":
                messages.error(request, "You are already registered for this event.")
            elif confirmed_total(event.pk) >= event.capacity:
                messages.error(request, "This event is full.")
            elif reg:
                reg.status = "confirmed"
                reg.save(update_fields=["status"])
                messages.success(request, "You are registered again.")
            else:
                EventRegistration.objects.create(event=event, user=request.current_user)
                messages.success(request, "You are registered for this event.")
    except IntegrityError as exc:
        messages.error(request, error_text(exc))
    return back(request, "event_detail", event_id)


@require_roles("student")
@require_POST
def registration_cancel(request, registration_id):
    with transaction.atomic():
        reg = get_object_or_404(EventRegistration.objects.select_for_update(of=("self",)).select_related("event"),
                                pk=registration_id, user=request.current_user)
        if reg.status != "confirmed" or reg.event.start_at <= timezone.now() or has_attendance(reg):
            messages.error(request, "This registration cannot be cancelled.")
        else:
            reg.status = "cancelled"
            reg.save(update_fields=["status"])
            messages.success(request, "Your registration was cancelled.")
    return back(request, "event_detail", reg.event_id)


@require_roles("student")
def my_registrations(request):
    rows = list(EventRegistration.objects.filter(user=request.current_user).select_related("event__club").order_by("-event__start_at"))
    now = timezone.now()
    for r in rows:
        r.attended = has_attendance(r)
        future = r.event.start_at > now and r.event.club.status == "active"
        r.student_can_cancel = r.status == "confirmed" and r.event.start_at > now and not r.attended
        r.can_confirm = r.status == "cancelled" and future and confirmed_total(r.event_id) < r.event.capacity
    return render(request, "student/registrations.html", {"registrations": rows})


# ---------- officer / admin: registrations ----------
def managed_event(request, club_id, event_id):
    club = club_scope(request, club_id)
    event = get_object_or_404(event_rows(Event.objects.filter(club=club)), pk=event_id)
    event.confirmed, event.cancelled, event.attended = event.confirmed_count, event.cancelled_count, event.attended_count
    return club, event


@require_roles(*MANAGERS)
def manage_registrations(request, club_id, event_id):
    club, event = managed_event(request, club_id, event_id)
    rows = list(EventRegistration.objects.filter(event=event).select_related("user").order_by("registered_at", "registration_id"))
    for r in rows:
        r.attended = has_attendance(r)
        r.can_cancel = r.status == "confirmed" and not r.attended
        r.can_confirm = r.status == "cancelled" and event.places_left > 0
        r.can_delete = not r.attended
    taken = [r.user_id for r in rows]
    students = User.objects.filter(role="student").exclude(pk__in=taken).defer("password_hash") if request.current_user.role == "admin" else []
    return render(request, "manage/registrations.html", {"club": club, "event": event, "registrations": rows, "students": students})


@require_roles(*MANAGERS)
@require_POST
def manage_registration_update(request, club_id, event_id, registration_id):
    club = club_scope(request, club_id)
    status = request.POST.get("status")
    if status not in ("confirmed", "cancelled"):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied()
    with transaction.atomic():
        event = get_object_or_404(Event.objects.select_for_update(of=("self",)), pk=event_id, club=club)
        reg = get_object_or_404(EventRegistration.objects.select_for_update(), pk=registration_id, event=event)
        if status == "confirmed" and confirmed_total(event.pk) >= event.capacity:
            messages.error(request, "This event is full.")
        elif status == "cancelled" and has_attendance(reg):
            messages.error(request, "A registration with attendance cannot be cancelled.")
        else:
            reg.status = status
            reg.save(update_fields=["status"])
            messages.success(request, "Registration updated.")
    return redirect("manage_registrations", club.pk, event_id)


@require_roles("admin")
@require_POST
def manage_registration_create(request, club_id, event_id):
    club = club_scope(request, club_id)
    try:
        with transaction.atomic():
            event = get_object_or_404(Event.objects.select_for_update(of=("self",)), pk=event_id, club=club)
            student = User.objects.filter(pk=request.POST.get("user_id") or 0, role="student").first()
            if not student:
                messages.error(request, "Choose a student.")
            elif confirmed_total(event.pk) >= event.capacity:
                messages.error(request, "This event is full.")
            else:
                EventRegistration.objects.create(event=event, user=student)
                messages.success(request, "Registration created.")
    except IntegrityError as exc:
        messages.error(request, error_text(exc))
    return redirect("manage_registrations", club.pk, event_id)


@require_roles("admin")
@require_POST
def manage_registration_delete(request, club_id, event_id, registration_id):
    club = club_scope(request, club_id)
    with transaction.atomic():
        reg = get_object_or_404(EventRegistration.objects.select_for_update(), pk=registration_id, event_id=event_id, event__club=club)
        if has_attendance(reg):
            messages.error(request, "A registration with attendance cannot be deleted.")
        else:
            reg.delete()
            messages.success(request, "Registration deleted.")
    return redirect("manage_registrations", club.pk, event_id)


# ---------- officer / admin: announcements ----------
class AnnouncementForm(forms.Form):
    title = forms.CharField(max_length=150)
    content = forms.CharField(widget=forms.Textarea(attrs={"rows": 6}))


@require_roles(*MANAGERS)
def manage_announcements(request, club_id):
    club = club_scope(request, club_id)
    items = Announcement.objects.filter(club=club).annotate(author_name=F("author__name")).order_by("-published_at", "-announcement_id")
    return render(request, "manage/announcements.html", {"club": club, "announcements": items})


@require_roles(*MANAGERS)
@require_http_methods(["GET", "POST"])
def manage_announcement_form(request, club_id, announcement_id=None):
    club = club_scope(request, club_id)
    obj = get_object_or_404(Announcement, pk=announcement_id, club=club) if announcement_id else None
    initial = {"title": obj.title, "content": obj.content} if obj else None
    form = AnnouncementForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        if obj:
            obj.title, obj.content = form.cleaned_data["title"], form.cleaned_data["content"]
            obj.save(update_fields=["title", "content"])
            messages.success(request, "Announcement updated.")
        else:
            Announcement.objects.create(club=club, author=request.current_user, **form.cleaned_data)
            messages.success(request, "Announcement published.")
        return redirect("manage_announcements", club.pk)
    return render(request, "manage/announcement_form.html", {"club": club, "form": form, "is_new": obj is None})


@require_roles(*MANAGERS)
@require_POST
def manage_announcement_delete(request, club_id, announcement_id):
    club = club_scope(request, club_id)
    get_object_or_404(Announcement, pk=announcement_id, club=club).delete()
    messages.success(request, "Announcement deleted.")
    return redirect("manage_announcements", club.pk)


C = "manage/clubs/<int:club_id>/"
urlpatterns = [
    path("events/", event_list, name="event_list"),
    path("events/<int:event_id>/", event_detail, name="event_detail"),
    path("clubs/<int:club_id>/", club_detail, name="club_detail"),
    path("events/<int:event_id>/register/", event_register, name="event_register"),
    path("registrations/", my_registrations, name="my_registrations"),
    path("registrations/<int:registration_id>/cancel/", registration_cancel, name="registration_cancel"),
    path(C + "events/<int:event_id>/registrations/", manage_registrations, name="manage_registrations"),
    path(C + "events/<int:event_id>/registrations/new/", manage_registration_create, name="manage_registration_create"),
    path(C + "events/<int:event_id>/registrations/<int:registration_id>/update/", manage_registration_update, name="manage_registration_update"),
    path(C + "events/<int:event_id>/registrations/<int:registration_id>/delete/", manage_registration_delete, name="manage_registration_delete"),
    path(C + "announcements/", manage_announcements, name="manage_announcements"),
    path(C + "announcements/new/", manage_announcement_form, name="manage_announcement_create"),
    path(C + "announcements/<int:announcement_id>/edit/", manage_announcement_form, name="manage_announcement_edit"),
    path(C + "announcements/<int:announcement_id>/delete/", manage_announcement_delete, name="manage_announcement_delete"),
]
