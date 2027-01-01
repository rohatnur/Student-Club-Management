"""Real views for Yasemin's templates. PostgreSQL is the only data source."""
import hashlib

from django import forms
from django.contrib import messages
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, F
from django.middleware.csrf import rotate_token
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .access import assigned_club_ids, require_roles, start_session
from .errors import database_message
from .forms import LoginForm, ProfileForm, UserForm, CategoryForm, ClubForm, OfficerClubForm, MembershipForm, EventForm, RegistrationCreateForm, RegistrationStatusForm, AnnouncementForm, AttendanceForm, ReportFilterForm, EventSearchForm
from .models import User, Category, Club, Membership, Event, EventRegistration, Announcement, Attendance
from .services import save_form, check_legacy_email, DUMMY_HASH, change_registration, save_attendance, remove_attendance
from .reports import build_reports, report_defaults

MANAGERS = ("admin", "officer")


def current_user_context(request):
    user = getattr(request, "current_user", None)
    return {"current_user": {"user_id": user.pk, "name": user.name, "email": user.email,
                             "role": user.role} if user else None}


def errors_of(form):
    errors = {key: " ".join(value) for key, value in form.errors.items()}
    if "__all__" in errors:
        errors["form"] = errors.pop("__all__")
    return errors


def error_text(exc):
    if isinstance(exc, IntegrityError):
        return database_message(exc)
    return " ".join(exc.messages)


def notify_errors(request, form):
    for value in errors_of(form).values():
        messages.error(request, value)


def public_clubs():
    return Club.objects.filter(status="active")


def scope_clubs(user):
    qs = Club.objects.all()
    return qs if user.role == "admin" else qs.filter(pk__in=assigned_club_ids(user))


def club_scope(request, club_id):
    return get_object_or_404(scope_clubs(request.current_user).annotate(category_name=F("category__name")), pk=club_id)


def club_rows(qs):
    return qs.annotate(category_name=F("category__name"))


def event_rows(qs):
    return qs.annotate(
        club_name=F("club__name"),
        confirmed_count=Count("eventregistration", filter=Q(eventregistration__status="confirmed")),
        cancelled_count=Count("eventregistration", filter=Q(eventregistration__status="cancelled")),
        attended_count=Count("eventregistration", filter=Q(eventregistration__status="confirmed", eventregistration__attendance__isnull=False)),
        total_count=Count("eventregistration"),
    ).annotate(places_left=F("capacity")-F("confirmed_count"), confirmed=F("confirmed_count"), cancelled=F("cancelled_count"), attended=F("attended_count"))


def decorate_event(e):
    e.has_started = e.start_at <= timezone.now()
    e.can_delete = e.total_count == 0
    return e


def event_in_club(club, event_id, locked=False):
    qs = Event.objects.filter(club=club)
    if locked:
        qs = qs.select_for_update()
    return get_object_or_404(qs, pk=event_id)


def membership_rows(qs):
    return qs.annotate(club_name=F("club__name"), name=F("user__name"), email=F("user__email"))


@require_http_methods(["GET", "POST"])
def login(request):
    if request.current_user:
        return redirect("home")
    form = LoginForm(request.POST if request.method == "POST" else None)
    status = 200
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        key = "login:" + hashlib.sha256(request.META.get("REMOTE_ADDR", "unknown").encode()).hexdigest()
        if cache.get(key, 0) >= 20:
            form.add_error(None, "Too many login attempts. Try again in five minutes.")
            status = 429
        else:
            matches = list(User.objects.filter(email__iexact=email)[:2])
            user = matches[0] if len(matches) == 1 else None
            if check_password(form.cleaned_data["password"], user.password_hash if user else DUMMY_HASH) and user:
                cache.delete(key)
                start_session(request, user)
                rotate_token(request)
                return redirect("home")
            cache.set(key, cache.get(key, 0)+1, timeout=300)
            form.add_error(None, "Incorrect email or password.")
    return render(request, "auth/login.html", {"errors": errors_of(form), "values": {"email": request.POST.get("email", "")}}, status=status)


@require_roles()
def home(request):
    return redirect({"student": "club_list", "admin": "user_list", "officer": "my_clubs"}[request.current_user.role])


@require_roles()
@require_POST
def logout(request):
    request.session.flush()
    rotate_token(request)
    return redirect("login")


@require_roles()
@require_http_methods(["GET", "POST"])
def profile(request):
    user = request.current_user
    values = {"name": user.name, "email": user.email, "role": user.role}
    errors = {}
    if request.method == "POST":
        form = ProfileForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = User.objects.select_for_update().get(pk=user.pk)
                    if not check_password(request.POST.get("current_password", ""), user.password_hash):
                        raise ValidationError("Enter your current password to save changes.")
                    check_legacy_email(form.cleaned_data["email"], user.pk)
                    user.name = form.cleaned_data["name"]
                    user.email = form.cleaned_data["email"]
                    user.save(update_fields=["name", "email"])
            except (ValidationError, IntegrityError) as exc:
                messages.error(request, error_text(exc))
            else:
                messages.success(request, "Profile updated.")
                return redirect("profile")
        else:
            errors = errors_of(form)
        values.update(name=request.POST.get("name", ""), email=request.POST.get("email", ""))
    return render(request, "account/profile.html", {"profile": values, "errors": errors})


@require_roles()
@require_POST
def password_change(request):
    form = forms.Form(request.POST)
    form.fields = {key: forms.CharField(max_length=128, strip=False) for key in ("current_password", "new_password", "confirm_password")}
    try:
        if not form.is_valid():
            raise ValidationError("Fill all password fields.")
        data = form.cleaned_data
        if data["new_password"] != data["confirm_password"]:
            raise ValidationError("New passwords must match.")
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.current_user.pk)
            if not check_password(data["current_password"], user.password_hash):
                raise ValidationError("Enter your current password.")
            validate_password(data["new_password"], user)
            user.password_hash = make_password(data["new_password"])
            user.save(update_fields=["password_hash"])
        start_session(request, user)
        rotate_token(request)
        messages.success(request, "Password changed.")
    except ValidationError as exc:
        messages.error(request, error_text(exc))
    return redirect("profile")


@require_roles()
def club_list(request):
    clubs = list(club_rows(public_clubs()))
    if request.current_user.role == "student":
        statuses = dict(Membership.objects.filter(user=request.current_user).values_list("club_id", "status"))
        for club in clubs:
            club.own_membership_status = statuses.get(club.pk)
    return render(request, "student/club_list.html", {"clubs": clubs})


@require_roles()
def club_detail(request, club_id):
    club = get_object_or_404(club_rows(Club.objects.all()), pk=club_id)
    membership = Membership.objects.filter(club=club, user=request.current_user).first() if request.current_user.role == "student" else None
    if club.status != "active" and not membership:
        from django.http import Http404
        raise Http404()
    return render(request, "student/club_detail.html", {"club": club, "membership": membership, "announcements": announcement_rows(club) if club.status == "active" else []})


@require_roles("student")
@require_POST
def membership_apply(request, club_id):
    try:
        with transaction.atomic():
            club = get_object_or_404(public_clubs().select_for_update(), pk=club_id)
            record = Membership.objects.select_for_update().filter(user=request.current_user, club=club).first()
            if not record:
                Membership.objects.create(user=request.current_user, club=club)
            elif record.membership_role == "member" and record.status in ("withdrawn", "rejected"):
                record.status = "pending"
                record.save(update_fields=["status"])
            else:
                raise ValidationError("You already have a membership or application for this club.")
        messages.success(request, "Membership application submitted.")
    except (ValidationError, IntegrityError) as exc:
        messages.error(request, error_text(exc))
    return redirect("my_memberships")


@require_roles("student")
def my_memberships(request):
    return render(request, "student/memberships.html", {"memberships": membership_rows(Membership.objects.filter(user=request.current_user))})


@require_roles("student")
@require_POST
def membership_withdraw(request, membership_id):
    changed = Membership.objects.filter(pk=membership_id, user=request.current_user, status__in=("pending", "approved"), membership_role="member").update(status="withdrawn")
    (messages.success if changed else messages.error)(request, "Membership withdrawn." if changed else "This membership cannot be withdrawn.")
    return redirect("my_memberships")


@require_roles(*MANAGERS)
def my_clubs(request):
    clubs = club_rows(scope_clubs(request.current_user)).annotate(
        member_count=Count("membership", filter=Q(membership__status="approved")),
        pending_count=Count("membership", filter=Q(membership__status="pending", membership__membership_role="member")))
    return render(request, "manage/my_clubs.html", {"clubs": clubs})


@require_roles(*MANAGERS)
@require_http_methods(["GET", "POST"])
def manage_club_edit(request, club_id):
    club = club_scope(request, club_id)
    if request.method == "POST":
        form = OfficerClubForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    row = get_object_or_404(scope_clubs(request.current_user).select_for_update(), pk=club.pk)
                    row.name, row.description = form.cleaned_data["name"], form.cleaned_data["description"]
                    row.save(update_fields=["name", "description"])
                messages.success(request, "Club updated.")
                return redirect("manage_club_edit", club.pk)
            except IntegrityError as exc:
                messages.error(request, error_text(exc))
        else:
            notify_errors(request, form)
        club.name, club.description = request.POST.get("name", ""), request.POST.get("description", "")
    return render(request, "manage/club_edit.html", {"club": club})


@require_roles(*MANAGERS)
def manage_members(request, club_id):
    club = club_scope(request, club_id)
    members = membership_rows(Membership.objects.filter(club=club))
    return render(request, "manage/members.html", {"club": club, "pending": members.filter(status="pending", membership_role="member"), "members": members.exclude(status="pending")})


@require_roles(*MANAGERS)
@require_POST
def manage_membership_decide(request, club_id, membership_id):
    club = club_scope(request, club_id)
    status = request.POST.get("status")
    if status not in ("approved", "rejected", "withdrawn"):
        raise PermissionDenied()
    row = get_object_or_404(Membership, pk=membership_id, club=club, membership_role="member")
    expected = "approved" if status == "withdrawn" else "pending"
    changed = Membership.objects.filter(pk=row.pk, club=club, membership_role="member",
                                        status=expected).update(status=status)
    if status == "withdrawn":
        text = "Member removed." if changed else "This person is no longer an approved member."
    else:
        text = "Application updated." if changed else "Application is no longer pending."
    (messages.success if changed else messages.error)(request, text)
    return redirect("manage_members", club_id)


def admin_form(request, entity, cls, template, key, obj, back, extra=None, aliases=None):
    extra = extra or {}
    fields = cls.base_fields
    data = request.POST.copy()
    for form_key, posted_key in (aliases or {}).items():
        data[form_key] = data.get(posted_key, "")
    initial = {}
    if obj:
        for name in fields:
            if name != "password":
                initial[name] = getattr(obj, name+"_id", getattr(obj, name, "")) if name in ("category", "user", "club") else getattr(obj, name, "")
    form = cls(data if request.method == "POST" else None, initial=initial, **({"editing": bool(obj)} if cls in (UserForm, MembershipForm) else {}))
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                locked = type(obj).objects.select_for_update().get(pk=obj.pk) if obj else None
                save_form(entity, request.current_user, locked, form.cleaned_data)
            messages.success(request, "Record saved.")
            if entity == "users" and obj and obj.pk == request.current_user.pk and form.cleaned_data.get("password"):
                request.session.flush()
                return redirect("login")
            return redirect(back)
        except (IntegrityError, ValidationError) as exc:
            form.add_error(None, error_text(exc))
    values = dict(initial)
    if request.method == "POST":
        values.update({name: data.get(name, "") for name in fields if name != "password"})
    if obj:
        values[obj._meta.pk.name] = obj.pk
    for form_key, posted_key in (aliases or {}).items():
        values[posted_key] = values.get(form_key, "")
    errors = errors_of(form)
    for form_key, posted_key in (aliases or {}).items():
        if form_key in errors:
            errors[posted_key] = errors[form_key]
    return render(request, template, {key: values, "is_new": obj is None, "errors": errors, **extra})


@require_roles("admin")
def user_list(request):
    rows = User.objects.defer("password_hash")
    for u in rows:
        u.can_delete = not (Membership.objects.filter(user=u).exists() or EventRegistration.objects.filter(user=u).exists() or Announcement.objects.filter(author=u).exists())
    return render(request, "sysadmin/users.html", {"users": rows})


@require_roles("admin")
@require_http_methods(["GET", "POST"])
def user_form(request, user_id=None):
    obj = get_object_or_404(User, pk=user_id) if user_id is not None else None
    return admin_form(request, "users", UserForm, "sysadmin/user_form.html", "user_obj", obj, "user_list")


def delete_row(request, row, destination, *args):
    try:
        with transaction.atomic():
            get_object_or_404(type(row).objects.select_for_update(), pk=row.pk).delete()
        messages.success(request, "Record deleted.")
    except IntegrityError as exc:
        messages.error(request, error_text(exc))
    return redirect(destination, *args)


@require_roles("admin")
@require_POST
def user_delete(request, user_id):
    if request.current_user.pk == user_id:
        raise PermissionDenied()
    return delete_row(request, get_object_or_404(User, pk=user_id), "user_list")


@require_roles("admin")
def category_list(request):
    return render(request, "sysadmin/categories.html", {"categories": Category.objects.annotate(club_count=Count("club"))})


@require_roles("admin")
@require_POST
def category_save(request, category_id=None):
    obj = get_object_or_404(Category, pk=category_id) if category_id is not None else None
    form = CategoryForm(request.POST)
    if form.is_valid():
        try:
            with transaction.atomic():
                save_form("categories", request.current_user, obj, form.cleaned_data)
            messages.success(request, "Category saved.")
        except IntegrityError as exc:
            messages.error(request, error_text(exc))
    else:
        notify_errors(request, form)
    return redirect("category_list")


@require_roles("admin")
@require_POST
def category_delete(request, category_id):
    return delete_row(request, get_object_or_404(Category, pk=category_id), "category_list")


@require_roles("admin")
def admin_club_list(request):
    clubs = club_rows(Club.objects.all())
    for c in clubs:
        c.can_delete = not (Membership.objects.filter(club=c).exists() or Event.objects.filter(club=c).exists() or Announcement.objects.filter(club=c).exists())
    return render(request, "sysadmin/clubs.html", {"clubs": clubs})


@require_roles("admin")
@require_http_methods(["GET", "POST"])
def admin_club_form(request, club_id=None):
    obj = get_object_or_404(Club, pk=club_id) if club_id is not None else None
    return admin_form(request, "clubs", ClubForm, "sysadmin/club_form.html", "club", obj, "admin_club_list",
                      {"categories": Category.objects.all()}, {"category": "category_id"})


@require_roles("admin")
@require_POST
def admin_club_delete(request, club_id):
    return delete_row(request, get_object_or_404(Club, pk=club_id), "admin_club_list")


@require_roles("admin")
def membership_list(request):
    return render(request, "sysadmin/memberships.html", {
        "memberships": membership_rows(Membership.objects.all()),
        "users": User.objects.defer("password_hash"), "clubs": Club.objects.all()})


@require_roles("admin")
@require_POST
def membership_save(request, membership_id=None):
    obj = get_object_or_404(Membership, pk=membership_id) if membership_id is not None else None
    data = request.POST.copy()
    data["user"] = data.get("user_id", "")
    data["club"] = data.get("club_id", "")
    initial = {"user": obj.user_id, "club": obj.club_id} if obj else {}
    form = MembershipForm(data, initial=initial, editing=bool(obj))
    if form.is_valid():
        try:
            with transaction.atomic():
                lock = Membership.objects.select_for_update().get(pk=obj.pk) if obj else None
                save_form("memberships", request.current_user, lock, form.cleaned_data)
            messages.success(request, "Membership saved.")
        except (IntegrityError, ValidationError) as exc:
            messages.error(request, error_text(exc))
    else:
        notify_errors(request, form)
    return redirect("membership_list")


@require_roles("admin")
@require_POST
def membership_delete(request, membership_id):
    return delete_row(request, get_object_or_404(Membership, pk=membership_id), "membership_list")


@require_roles(*MANAGERS)
def manage_event_index(request):
    clubs = scope_clubs(request.current_user).annotate(event_count=Count("event"))
    return render(request, "manage/event_index.html", {"clubs": clubs})


@require_roles(*MANAGERS)
def manage_events(request, club_id):
    club = club_scope(request, club_id)
    events = [decorate_event(e) for e in event_rows(Event.objects.filter(club=club))]
    return render(request, "manage/events.html", {"club": club, "events": events})


@require_roles(*MANAGERS)
@require_http_methods(["GET", "POST"])
def manage_event_form(request, club_id, event_id=None):
    club = club_scope(request, club_id)
    event = decorate_event(get_object_or_404(event_rows(Event.objects.filter(club=club)), pk=event_id)) if event_id is not None else None
    data = request.POST.copy()
    data["club"] = club.pk
    form = EventForm(data if request.method == "POST" else None, club_queryset=Club.objects.filter(pk=club.pk))
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                locked = event_in_club(club, event_id, True) if event else None
                save_form("events", request.current_user, locked, form.cleaned_data)
            messages.success(request, "Event saved.")
            return redirect("manage_events", club.pk)
        except (ValidationError, IntegrityError) as exc:
            form.add_error(None, error_text(exc))
    values = event or {"capacity": 1}
    if event:
        details = event.details or {}
        event.location = details.get("location", "")
        event.tags = ", ".join(str(tag) for tag in (details.get("tags") or []))
        event.requirements = details.get("requirements", "")
    if request.method == "POST":
        values = {name: data.get(name, "") for name in (
            "title", "start_at", "end_at", "capacity", "location", "tags", "requirements")}
        if event:
            values.update(event_id=event.pk, confirmed_count=event.confirmed_count)
    return render(request, "manage/event_form.html", {
        "club": club, "event": values, "is_new": event is None, "errors": errors_of(form)})


@require_roles(*MANAGERS)
@require_POST
def manage_event_delete(request, club_id, event_id):
    club = club_scope(request, club_id)

    try:
        with transaction.atomic():
            event = event_in_club(club, event_id, True)

            if EventRegistration.objects.filter(event=event).exists():
                raise ValidationError(
                    "This record cannot be changed or deleted because related records exist."
                )

            event.delete()

        messages.success(request, "Record deleted.")

    except (ValidationError, IntegrityError) as exc:
        messages.error(request, error_text(exc))

    return redirect("manage_events", club.pk)

@require_roles()
def event_list(request):
    form = EventSearchForm(request.GET)
    queryset = Event.objects.filter(club__status="active", start_at__gt=timezone.now())
    tag = ""
    if form.is_valid():
        tag = form.cleaned_data["tag"]
        location = form.cleaned_data["location"]
        if tag:
            queryset = queryset.filter(details__contains={"tags": [tag]})
        if location:
            queryset = queryset.filter(details__location__iexact=location)
    else:
        queryset = queryset.none()
        notify_errors(request, form)
    events = [decorate_event(e) for e in event_rows(queryset)]
    add_own_registration(request, events)
    return render(request, "student/event_list.html", {"events": events, "tag": tag})


@require_roles()
def event_detail(request, event_id):
    event = decorate_event(get_object_or_404(event_rows(Event.objects.filter(club__status="active")), pk=event_id))
    add_own_registration(request, [event])
    return render(request, "student/event_detail.html", {"event": event, "registration": event.own_registration})


# Week 3: event registrations
def add_own_registration(request, events):
    own = {}
    if request.current_user.role == "student":
        own = {r.event_id: r for r in EventRegistration.objects.filter(
            user=request.current_user, event_id__in=[e.pk for e in events]
        ).select_related("attendance")}
    for event in events:
        event.own_registration = own.get(event.pk)
        record = event.own_registration
        student = request.current_user.role == "student"
        event.can_register = (student and not event.has_started and event.places_left > 0
                              and (record is None or record.status == "cancelled")
                              and not (record and hasattr(record, "attendance")))
        event.can_cancel = (student and not event.has_started and record is not None
                            and record.status == "confirmed" and not hasattr(record, "attendance"))


def registration_rows(qs):
    rows = qs.select_related("event", "event__club", "user", "attendance").order_by("-registered_at", "-registration_id")
    for row in rows:
        row.attended = hasattr(row, "attendance")
        row.can_cancel = row.status == "confirmed" and not row.attended
        row.can_confirm = (row.status == "cancelled" and not row.attended
                           and row.event.start_at > timezone.now() and row.event.club.status == "active")
        row.can_delete = not row.attended
        row.student_can_cancel = row.can_cancel and row.event.start_at > timezone.now()
    return rows


@require_roles("student")
def my_registrations(request):
    rows = registration_rows(EventRegistration.objects.filter(user=request.current_user))
    for row in rows:
        row.can_cancel = row.student_can_cancel
        if row.can_confirm:
            row.can_confirm = EventRegistration.objects.filter(
                event_id=row.event_id, status="confirmed").count() < row.event.capacity
    return render(request, "student/registrations.html", {"registrations": rows})


@require_roles("student")
@require_POST
def event_register(request, event_id):
    try:
        change_registration(event_id, request.current_user.pk, "confirmed", student_action=True)
        messages.success(request, "Registration confirmed.")
    except (ValidationError, IntegrityError) as exc:
        messages.error(request, error_text(exc))
    return redirect("my_registrations")


@require_roles("student")
@require_POST
def registration_cancel(request, registration_id):
    row = get_object_or_404(EventRegistration, pk=registration_id, user=request.current_user)
    try:
        change_registration(row.event_id, request.current_user.pk, "cancelled",
                            record_id=row.pk, student_action=True)
        messages.success(request, "Registration cancelled.")
    except (ValidationError, IntegrityError) as exc:
        messages.error(request, error_text(exc))
    return redirect("my_registrations")


@require_roles(*MANAGERS)
def manage_registrations(request, club_id, event_id):
    club = club_scope(request, club_id)
    event = decorate_event(get_object_or_404(event_rows(Event.objects.filter(club=club)), pk=event_id))
    return render(request, "manage/registrations.html", {
        "club": club, "event": event,
        "registrations": registration_rows(EventRegistration.objects.filter(event=event)),
        "students": User.objects.filter(role="student").defer("password_hash") if request.current_user.role == "admin" else [],
    })


@require_roles("admin")
@require_POST
def manage_registration_create(request, club_id, event_id):
    club = club_scope(request, club_id)
    event_in_club(club, event_id)
    form = RegistrationCreateForm(request.POST)
    if form.is_valid():
        try:
            change_registration(event_id, form.cleaned_data["user_id"].pk, "confirmed",
                                club_id=club.pk, create_only=True)
            messages.success(request, "Registration created.")
        except (ValidationError, IntegrityError) as exc:
            messages.error(request, error_text(exc))
    else:
        notify_errors(request, form)
    return redirect("manage_registrations", club_id, event_id)


@require_roles(*MANAGERS)
@require_POST
def manage_registration_update(request, club_id, event_id, registration_id):
    club = club_scope(request, club_id)
    row = get_object_or_404(EventRegistration, pk=registration_id, event_id=event_id, event__club=club)
    form = RegistrationStatusForm(request.POST)
    if form.is_valid():
        try:
            change_registration(event_id, row.user_id, form.cleaned_data["status"],
                                club_id=club.pk, record_id=row.pk)
            messages.success(request, "Registration updated.")
        except (ValidationError, IntegrityError) as exc:
            messages.error(request, error_text(exc))
    else:
        notify_errors(request, form)
    return redirect("manage_registrations", club_id, event_id)


@require_roles("admin")
@require_POST
def manage_registration_delete(request, club_id, event_id, registration_id):
    club = club_scope(request, club_id)
    row = get_object_or_404(EventRegistration, pk=registration_id, event_id=event_id, event__club=club)
    try:
        change_registration(event_id, row.user_id, "delete", club_id=club.pk, record_id=row.pk)
        messages.success(request, "Registration deleted.")
    except (ValidationError, IntegrityError) as exc:
        messages.error(request, error_text(exc))
    return redirect("manage_registrations", club_id, event_id)


# Week 3: announcements
def announcement_rows(club):
    return Announcement.objects.filter(club=club).annotate(
        author_name=F("author__name")).order_by("-published_at", "-announcement_id")


@require_roles(*MANAGERS)
def manage_announcements(request, club_id):
    club = club_scope(request, club_id)
    return render(request, "manage/announcements.html", {"club": club, "announcements": announcement_rows(club)})


@require_roles(*MANAGERS)
@require_http_methods(["GET", "POST"])
def manage_announcement_form(request, club_id, announcement_id=None):
    club = club_scope(request, club_id)
    obj = get_object_or_404(Announcement, pk=announcement_id, club=club) if announcement_id is not None else None
    form = AnnouncementForm(request.POST if request.method == "POST" else None,
                            initial={"title": obj.title, "content": obj.content} if obj else {})
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if obj:
                    locked = get_object_or_404(Announcement.objects.select_for_update(), pk=obj.pk, club=club)
                    locked.title = form.cleaned_data["title"]
                    locked.content = form.cleaned_data["content"]
                    locked.save(update_fields=["title", "content"])
                else:
                    Announcement.objects.create(club=club, author=request.current_user, **form.cleaned_data)
            messages.success(request, "Announcement saved.")
            return redirect("manage_announcements", club_id)
        except IntegrityError as exc:
            form.add_error(None, error_text(exc))
    return render(request, "manage/announcement_form.html", {
        "club": club, "announcement": obj, "form": form, "is_new": obj is None, "errors": errors_of(form),
    })


@require_roles(*MANAGERS)
@require_POST
def manage_announcement_delete(request, club_id, announcement_id):
    club = club_scope(request, club_id)
    return delete_row(request, get_object_or_404(Announcement, pk=announcement_id, club=club),
                      "manage_announcements", club_id)


# Week 4: attendance and reports.
@require_roles("student")
@require_http_methods(["GET", "HEAD"])
def my_attendance(request):
    registrations = EventRegistration.objects.filter(
        user=request.current_user, status="confirmed", event__end_at__lte=timezone.now()
    ).select_related("event", "event__club", "attendance").order_by("-event__start_at", "-registration_id")
    return render(request, "student/attendance.html", {"registrations": registrations})


@require_roles(*MANAGERS)
@require_http_methods(["GET", "HEAD"])
def manage_attendance(request, club_id, event_id):
    club = club_scope(request, club_id)
    event = event_in_club(club, event_id)
    registrations = registration_rows(EventRegistration.objects.filter(event=event))
    finished = event.end_at <= timezone.now()
    for row in registrations:
        row.can_mark = finished and row.status == "confirmed"
        row.attendance_time = (row.attendance.attended_at if row.attended else event.start_at)
        row.attendance_input = row.attendance_time.strftime("%Y-%m-%dT%H:%M:%S")
    return render(request, "manage/attendance.html", {
        "club": club, "event": event, "registrations": registrations, "event_finished": finished,
    })


def attendance_save_view(request, club_id, event_id, registration_id, editing):
    club = club_scope(request, club_id)
    event_in_club(club, event_id)
    # Validate object scope also on invalid form input.
    get_object_or_404(EventRegistration, pk=registration_id, event_id=event_id)
    form = AttendanceForm(request.POST)
    if form.is_valid():
        try:
            save_attendance(club.pk, event_id, registration_id, form.cleaned_data["attended_at"], editing=editing)
            messages.success(request, "Attendance updated." if editing else "Attendance recorded.")
        except (ValidationError, IntegrityError) as exc:
            messages.error(request, error_text(exc))
    else:
        notify_errors(request, form)
    return redirect("manage_attendance", club_id, event_id)


@require_roles(*MANAGERS)
@require_POST
def manage_attendance_create(request, club_id, event_id, registration_id):
    return attendance_save_view(request, club_id, event_id, registration_id, editing=False)


@require_roles(*MANAGERS)
@require_POST
def manage_attendance_update(request, club_id, event_id, registration_id):
    return attendance_save_view(request, club_id, event_id, registration_id, editing=True)


@require_roles(*MANAGERS)
@require_POST
def manage_attendance_delete(request, club_id, event_id, registration_id):
    club = club_scope(request, club_id)
    try:
        remove_attendance(club.pk, event_id, registration_id)
        messages.success(request, "Attendance removed.")
    except (ValidationError, IntegrityError) as exc:
        messages.error(request, error_text(exc))
    return redirect("manage_attendance", club_id, event_id)


@require_roles(*MANAGERS)
@require_http_methods(["GET", "HEAD"])
def reports(request):
    defaults = report_defaults()
    data = request.GET.copy()
    for key, value in defaults.items():
        if key not in data:
            data[key] = value.isoformat()
    form = ReportFilterForm(data)
    results = {"r01": [], "r02": [], "r03": [], "r04": [], "r05": []}
    valid = form.is_valid()
    if valid:
        results = build_reports(request.current_user, form.cleaned_data["start_date"],
                                form.cleaned_data["end_date"], form.cleaned_data["category_id"])
    return render(request, "manage/reports.html", {"filter_form": form, "reports_valid": valid, **results})
