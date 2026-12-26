"""
Views for Week 2 screens: C01/C03 login/logout, S01, S02, O01, O02,
A01-A04 and the basic event CRUD (A05/O03).

Rules every write view follows:
  * POST only (CSRF token required by the middleware),
  * role check on the server (permissions.gate / roles_required),
  * object-level check (a student only touches own memberships, an officer
    only touches clubs assigned to them),
  * data-layer errors (UNIQUE / CHECK / FK RESTRICT) become readable messages.
"""
import datetime

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import constants as C
from .forms import (AssignOfficerForm, CategoryForm, ClubForm, ClubInfoForm, EventForm,
                    LoginForm, MembershipForm, UserForm)
from .permissions import gate, login_required, roles_required
from .services import BackendError, get_backend


# ------------------------------------------------------------------ helpers
def cell(text, href=None, badge=None):
    return {"text": text, "href": href, "badge": badge}


def link(label, url):
    return {"kind": "link", "label": label, "url": url}


def post(label, url, danger=False, confirm=None, field=None):
    action = {"kind": "post", "label": label, "url": url, "danger": danger, "confirm": confirm}
    if field:
        action["field_name"], action["field_value"] = field
    return action


def note(text):
    return {"kind": "note", "label": text}


def fmt_date(value):
    return value.strftime("%b %d, %Y") if isinstance(value, datetime.date) else ""


def status_label(status):
    return C.label_of(C.MEMBERSHIP_STATUSES, status)


def safe_next(request):
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return None


def person(user):
    return f"{user['full_name']} ({user['email']})"


def csrf_failure(request, reason=""):
    response = render(request, "403.html", {
        "message": "Your session expired or the form was opened in another tab. Reload the page and try again.",
    }, status=403)
    return response


# --------------------------------------------------------------------- auth
def home(request):
    if request.ui_user is None:
        return redirect("ui:login")
    return redirect(C.ROLE_HOME[request.ui_user["role"]])


def login_view(request):
    if request.ui_user is not None:
        return redirect(C.ROLE_HOME[request.ui_user["role"]])
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            user = get_backend().authenticate(form.cleaned_data["email"], form.cleaned_data["password"])
            if user:
                request.session.cycle_key()
                request.session[C.SESSION_KEY] = user["id"]
                return redirect(safe_next(request) or reverse(C.ROLE_HOME[user["role"]]))
            form.add_error(None, "Email or password is incorrect.")
    else:
        form = LoginForm()
    return render(request, "ui/login.html", {
        "form": form, "next": request.GET.get("next", ""), "submit_label": "Log in",
    })


@require_POST
def logout_view(request):
    request.session.flush()
    messages.success(request, "You have been logged out.")
    return redirect("ui:login")


# ------------------------------------------------------ S01 / S02 (student)
@login_required
def clubs_list(request):
    b = get_backend()
    categories = {c["id"]: c["name"] for c in b.list("categories")}
    mine = {}
    if request.ui_user["role"] == "student":
        mine = {m["club_id"]: m for m in b.list_memberships(user_id=request.ui_user["id"])}
    clubs = []
    for club in b.list("clubs"):
        if club["status"] != "active":
            continue
        m = mine.get(club["id"])
        clubs.append({
            "name": club["name"],
            "description": club["description"],
            "category": categories.get(club["category_id"], ""),
            "url": reverse("ui:club_detail", args=[club["id"]]),
            "membership": {"status": m["status"], "label": status_label(m["status"])} if m else None,
        })
    return render(request, "ui/clubs_list.html", {"clubs": clubs})


@login_required
def club_detail(request, club_id):
    b = get_backend()
    club = b.get("clubs", club_id)
    is_student = request.ui_user["role"] == "student"
    if club is None or (club["status"] != "active" and is_student):
        raise Http404
    category = b.get("categories", club["category_id"])
    membership = None
    if is_student:
        m = b.find_membership(request.ui_user["id"], club_id)
        if m:
            membership = {**m, "label": status_label(m["status"])}
    can_manage = request.ui_user["role"] == "admin" or any(
        c["id"] == club_id for c in b.clubs_of_officer(request.ui_user["id"])
    )
    return render(request, "ui/club_detail.html", {
        "club": club,
        "category": category["name"] if category else "",
        "membership": membership,
        "is_student": is_student,
        "can_manage": can_manage,
    })


@require_POST
@roles_required("student")
def club_apply(request, club_id):
    try:
        get_backend().apply_to_club(request.ui_user["id"], club_id)
        messages.success(request, "Application sent. An officer will review it.")
    except BackendError as e:
        messages.error(request, e.message)
    return redirect("ui:club_detail", club_id=club_id)


@roles_required("student")
def my_memberships(request):
    b = get_backend()
    clubs = {c["id"]: c for c in b.list("clubs")}
    categories = {c["id"]: c["name"] for c in b.list("categories")}
    rows = []
    for m in b.list_memberships(user_id=request.ui_user["id"]):
        club = clubs[m["club_id"]]
        href = reverse("ui:club_detail", args=[club["id"]]) if club["status"] == "active" else None
        if m["status"] in ("pending", "active"):
            action = post("Withdraw", reverse("ui:membership_withdraw", args=[m["id"]]), danger=True,
                          confirm=f"Withdraw from {club['name']}?")
        elif club["status"] == "active":
            action = post("Reapply", reverse("ui:membership_reapply", args=[m["id"]]))
        else:
            action = note("Club is not active")
        rows.append({
            "cells": [cell(club["name"], href=href), cell(categories.get(club["category_id"], "")),
                      cell(status_label(m["status"]), badge=m["status"])],
            "actions": [action],
        })
    return render(request, "ui/my_memberships.html", {
        "columns": ("Club", "Category", "Status"), "rows": rows,
        "empty_text": "You have not applied to any club yet.",
        "browse_url": reverse("ui:clubs"),
    })


def _own_membership(request, membership_id):
    m = get_backend().get("memberships", membership_id)
    if m is None:
        raise Http404
    if m["user_id"] != request.ui_user["id"]:
        raise PermissionDenied
    return m


def _membership_action(request, membership_id, method_name, success):
    _own_membership(request, membership_id)
    try:
        getattr(get_backend(), method_name)(membership_id)
        messages.success(request, success)
    except BackendError as e:
        messages.error(request, e.message)
    return redirect(safe_next(request) or reverse("ui:my_memberships"))


@require_POST
@roles_required("student")
def membership_withdraw(request, membership_id):
    return _membership_action(request, membership_id, "withdraw_membership", "Membership withdrawn.")


@require_POST
@roles_required("student")
def membership_reapply(request, membership_id):
    return _membership_action(request, membership_id, "reapply_membership",
                              "Application sent again. An officer will review it.")


# ------------------------------------------------------- O01 / O02 (officer)
def _require_club_access(request, club_id):
    b = get_backend()
    club = b.get("clubs", club_id)
    if club is None:
        raise Http404
    if request.ui_user["role"] != "admin" and club["officer_id"] != request.ui_user["id"]:
        raise PermissionDenied
    return club


def manage_clubs(request):
    denied = gate(request, ("officer", "admin"))
    if denied:
        return denied
    if request.ui_user["role"] == "admin":
        return crud_list(request, "clubs")
    b = get_backend()
    categories = {c["id"]: c["name"] for c in b.list("categories")}
    cards = []
    for club in b.clubs_of_officer(request.ui_user["id"]):
        memberships = b.list_memberships(club_id=club["id"])
        cards.append({
            "name": club["name"],
            "description": club["description"],
            "category": categories.get(club["category_id"], ""),
            "status": club["status"],
            "status_label": C.label_of(C.CLUB_STATUSES, club["status"]),
            "pending": sum(1 for m in memberships if m["status"] == "pending"),
            "members": sum(1 for m in memberships if m["status"] == "active"),
            "url": reverse("ui:manage_club_detail", args=[club["id"]]),
        })
    return render(request, "ui/officer_clubs.html", {"cards": cards})


@roles_required("officer", "admin")
def manage_club_detail(request, club_id):
    b = get_backend()
    club = _require_club_access(request, club_id)
    if request.method == "POST":
        form = ClubInfoForm(request.POST)
        if form.is_valid():
            try:
                b.update("clubs", club_id, {"name": form.cleaned_data["name"],
                                            "description": form.cleaned_data["description"]})
            except BackendError as e:
                form.add_error(e.field if e.field in form.fields else None, e.message)
            else:
                messages.success(request, "Club details saved.")
                return redirect("ui:manage_club_detail", club_id=club_id)
    else:
        form = ClubInfoForm(initial={"name": club["name"], "description": club["description"]})

    users = {u["id"]: u for u in b.list("users")}
    decide_url = lambda m: reverse("ui:membership_decide", args=[m["id"]])  # noqa: E731
    pending, members = [], []
    for m in b.list_memberships(club_id=club_id):
        student = users.get(m["user_id"], {"full_name": "Unknown", "email": ""})
        if m["status"] == "pending":
            pending.append({
                "cells": [cell(student["full_name"]), cell(student["email"])],
                "actions": [
                    post("Approve", decide_url(m), field=("decision", "active")),
                    post("Reject", decide_url(m), danger=True, field=("decision", "rejected"),
                         confirm=f"Reject {student['full_name']}'s application?"),
                ],
            })
        elif m["status"] == "active":
            members.append({"cells": [cell(student["full_name"]), cell(student["email"]),
                                      cell(status_label(m["status"]), badge=m["status"])], "actions": []})
    category = b.get("categories", club["category_id"])
    return render(request, "ui/manage_club_detail.html", {
        "club": club,
        "club_status_label": C.label_of(C.CLUB_STATUSES, club["status"]),
        "category": category["name"] if category else "",
        "form": form,
        "submit_label": "Save changes",
        "pending_columns": ("Student", "Email"), "pending_rows": pending,
        "member_columns": ("Student", "Email", "Status"), "member_rows": members,
        "back_url": reverse("ui:manage_clubs"),
    })


@require_POST
def membership_decide(request, membership_id):
    denied = gate(request, ("officer", "admin"))
    if denied:
        return denied
    b = get_backend()
    m = b.get("memberships", membership_id)
    if m is None:
        raise Http404
    _require_club_access(request, m["club_id"])
    decision = request.POST.get("decision")
    try:
        b.decide_membership(membership_id, decision)
        messages.success(request, "Application approved." if decision == "active" else "Application rejected.")
    except BackendError as e:
        messages.error(request, e.message)
    return redirect("ui:manage_club_detail", club_id=m["club_id"])


# ------------------------------------------- A01-A05 / O03 (shared CRUD)
class Entity:
    """One manageable table. Generic list/form/delete views read these hooks."""
    key = table = title = singular = empty_text = create_label = ""
    roles = ("admin",)
    columns = ()

    def objects(self, request, b):
        return b.list(self.table)

    def allowed(self, request, b, obj):
        return True

    def can_create(self, request, b):
        return True

    def empty_for(self, request, b):
        return self.empty_text

    def context(self, request, b):
        return {}

    def form(self, request, b, data, obj):
        raise NotImplementedError

    def values(self, cleaned):
        return dict(cleaned)

    def check(self, request, b, obj, cleaned):
        """Extra business rule; raise BackendError(message, field)."""

    def cells(self, ctx, obj):
        raise NotImplementedError

    def extra_actions(self, obj):
        return []

    def delete_blocked(self, request, obj):
        return ""


class UsersEntity(Entity):
    key, table, title, singular = "users", "users", "Users", "User"
    columns = ("Name", "Email", "Role")
    empty_text = "No users yet."
    create_label = "Add user"

    def form(self, request, b, data, obj):
        initial = {k: obj[k] for k in ("full_name", "email", "role")} if obj else None
        return UserForm(data, initial=initial, is_edit=obj is not None)

    def check(self, request, b, obj, cleaned):
        if obj and obj["id"] == request.ui_user["id"] and cleaned["role"] != "admin":
            raise BackendError("You cannot change your own role.", "role")

    def cells(self, ctx, u):
        return [cell(u["full_name"]), cell(u["email"]), cell(C.label_of(C.ROLES, u["role"]), badge=u["role"])]

    def delete_blocked(self, request, obj):
        return "This is your own account" if obj["id"] == request.ui_user["id"] else ""


class CategoriesEntity(Entity):
    key, table, title, singular = "categories", "categories", "Categories", "Category"
    columns = ("Name", "Clubs")
    empty_text = "No categories yet."
    create_label = "Add category"

    def context(self, request, b):
        counts = {}
        for club in b.list("clubs"):
            counts[club["category_id"]] = counts.get(club["category_id"], 0) + 1
        return {"counts": counts}

    def form(self, request, b, data, obj):
        return CategoryForm(data, initial={"name": obj["name"]} if obj else None)

    def cells(self, ctx, c):
        return [cell(c["name"]), cell(str(ctx["counts"].get(c["id"], 0)))]


class ClubsEntity(Entity):
    key, table, title, singular = "clubs", "clubs", "Clubs", "Club"
    columns = ("Name", "Category", "Status", "Officer")
    empty_text = "No clubs yet."
    create_label = "Add club"

    def context(self, request, b):
        return {"categories": {c["id"]: c["name"] for c in b.list("categories")},
                "users": {u["id"]: u for u in b.list("users")}}

    def form(self, request, b, data, obj):
        categories = [(c["id"], c["name"]) for c in b.list("categories")]
        officers = [(u["id"], person(u)) for u in b.list("users") if u["role"] == "officer"]
        initial = {k: obj[k] for k in ("name", "description", "category_id", "status", "officer_id")} if obj else None
        return ClubForm(data, initial=initial, categories=categories, officers=officers)

    def cells(self, ctx, club):
        officer = ctx["users"].get(club["officer_id"])
        return [
            cell(club["name"], href=reverse("ui:manage_club_detail", args=[club["id"]])),
            cell(ctx["categories"].get(club["category_id"], "")),
            cell(C.label_of(C.CLUB_STATUSES, club["status"]), badge=club["status"]),
            cell(officer["full_name"] if officer else "Not assigned"),
        ]

    def extra_actions(self, club):
        return [link("Members", reverse("ui:manage_club_detail", args=[club["id"]]))]


class MembershipsEntity(Entity):
    key, table, title, singular = "memberships", "memberships", "Memberships", "Membership"
    columns = ("Student", "Club", "Status")
    empty_text = "No membership records yet."
    create_label = "Add membership"

    def context(self, request, b):
        return {"users": {u["id"]: u for u in b.list("users")},
                "clubs": {c["id"]: c for c in b.list("clubs")}}

    def form(self, request, b, data, obj):
        students = [(u["id"], person(u)) for u in b.list("users") if u["role"] == "student"]
        clubs = [(c["id"], c["name"]) for c in b.list("clubs")]
        initial = {k: obj[k] for k in ("user_id", "club_id", "status")} if obj else None
        return MembershipForm(data, initial=initial, students=students, clubs=clubs)

    def cells(self, ctx, m):
        student = ctx["users"].get(m["user_id"], {"full_name": "Unknown"})
        club = ctx["clubs"].get(m["club_id"], {"name": "Unknown"})
        return [cell(student["full_name"]), cell(club["name"]), cell(status_label(m["status"]), badge=m["status"])]


class EventsEntity(Entity):
    key, table, title, singular = "events", "events", "Events", "Event"
    roles = ("officer", "admin")
    columns = ("Title", "Club", "Date", "Location", "Capacity")
    empty_text = "No events yet."
    create_label = "Add event"

    def _my_club_ids(self, request, b):
        return {c["id"] for c in b.clubs_of_officer(request.ui_user["id"])}

    def _club_options(self, request, b):
        clubs = b.list("clubs")
        if request.ui_user["role"] == "officer":
            mine = self._my_club_ids(request, b)
            clubs = [c for c in clubs if c["id"] in mine]
        return clubs

    def objects(self, request, b):
        events = sorted(b.list("events"), key=lambda e: (e["event_date"], e["id"]))
        if request.ui_user["role"] == "officer":
            mine = self._my_club_ids(request, b)
            events = [e for e in events if e["club_id"] in mine]
        return events

    def allowed(self, request, b, obj):
        return request.ui_user["role"] == "admin" or obj["club_id"] in self._my_club_ids(request, b)

    def can_create(self, request, b):
        return bool(self._club_options(request, b))

    def empty_for(self, request, b):
        if not self.can_create(request, b):
            return "You are not assigned to a club yet, so you cannot manage events. Ask an admin to assign you."
        return self.empty_text

    def context(self, request, b):
        return {"clubs": {c["id"]: c["name"] for c in b.list("clubs")}}

    def form(self, request, b, data, obj):
        clubs = [(c["id"], c["name"]) for c in self._club_options(request, b)]
        initial = {k: obj[k] for k in ("club_id", "title", "description", "event_date", "location", "capacity")} if obj else None
        return EventForm(data, initial=initial, clubs=clubs)

    def cells(self, ctx, e):
        return [cell(e["title"]), cell(ctx["clubs"].get(e["club_id"], "")), cell(fmt_date(e["event_date"])),
                cell(e["location"] or "-"), cell(str(e["capacity"]))]

    def extra_actions(self, e):
        return [link("Participants", reverse("ui:event_registrations", args=[e["id"]])),
                link("Attendance", reverse("ui:event_attendance", args=[e["id"]]))]


ENTITIES = {e.key: e for e in (UsersEntity(), CategoriesEntity(), ClubsEntity(), MembershipsEntity(), EventsEntity())}


def crud_list(request, key, extra=None, template="ui/crud_list.html"):
    ent = ENTITIES[key]
    denied = gate(request, ent.roles)
    if denied:
        return denied
    b = get_backend()
    ctx = ent.context(request, b)
    rows = []
    for obj in ent.objects(request, b):
        actions = ent.extra_actions(obj)
        actions.append(link("Edit", reverse(f"ui:manage_{key}_edit", args=[obj["id"]])))
        reason = ent.delete_blocked(request, obj)
        used = b.usage(ent.table, obj["id"])
        if reason:
            actions.append(note(reason))
        elif used:
            actions.append(note(f"Can't delete: used by {used}"))
        else:
            actions.append(post("Delete", reverse(f"ui:manage_{key}_delete", args=[obj["id"]]), danger=True,
                                confirm=f"Delete this {ent.singular.lower()}? This cannot be undone."))
        rows.append({"cells": ent.cells(ctx, obj), "actions": actions})
    context = {
        "title": ent.title,
        "columns": ent.columns,
        "rows": rows,
        "empty_text": ent.empty_for(request, b),
        "create_url": reverse(f"ui:manage_{key}_new") if ent.can_create(request, b) else None,
        "create_label": ent.create_label,
    }
    context.update(extra or {})
    return render(request, template, context)


def crud_form(request, key, obj_id=None):
    ent = ENTITIES[key]
    denied = gate(request, ent.roles)
    if denied:
        return denied
    b = get_backend()
    list_url = reverse(f"ui:manage_{key}")
    obj = None
    if obj_id is not None:
        obj = b.get(ent.table, obj_id)
        if obj is None:
            raise Http404
        if not ent.allowed(request, b, obj):
            raise PermissionDenied
    elif not ent.can_create(request, b):
        messages.error(request, ent.empty_for(request, b))
        return redirect(list_url)

    if request.method == "POST":
        form = ent.form(request, b, request.POST, obj)
        if form.is_valid():
            try:
                ent.check(request, b, obj, form.cleaned_data)
                values = ent.values(form.cleaned_data)
                if obj:
                    b.update(ent.table, obj_id, values)
                else:
                    b.create(ent.table, values)
            except BackendError as e:
                form.add_error(e.field if e.field in form.fields else None, e.message)
            else:
                messages.success(request, f"{ent.singular} {'updated' if obj else 'created'}.")
                return redirect(list_url)
    else:
        form = ent.form(request, b, None, obj)

    return render(request, "ui/crud_form.html", {
        "title": f"Edit {ent.singular.lower()}" if obj else f"Add {ent.singular.lower()}",
        "form": form,
        "submit_label": "Save changes" if obj else ent.create_label,
        "cancel_url": list_url,
    })


def crud_delete(request, key, obj_id):
    ent = ENTITIES[key]
    denied = gate(request, ent.roles)
    if denied:
        return denied
    b = get_backend()
    obj = b.get(ent.table, obj_id)
    if obj is None:
        raise Http404
    if not ent.allowed(request, b, obj):
        raise PermissionDenied
    reason = ent.delete_blocked(request, obj)
    if reason:
        messages.error(request, f"Cannot delete: {reason.lower()}.")
    else:
        try:
            b.delete(ent.table, obj_id)
            messages.success(request, f"{ent.singular} deleted.")
        except BackendError as e:
            messages.error(request, e.message)
    return redirect(reverse(f"ui:manage_{key}"))


def manage_memberships(request):
    denied = gate(request, ("admin",))
    if denied:
        return denied
    b = get_backend()
    users = {u["id"]: u for u in b.list("users")}
    clubs = b.list("clubs")
    officers = [(u["id"], person(u)) for u in users.values() if u["role"] == "officer"]
    form = AssignOfficerForm(clubs=[(c["id"], c["name"]) for c in clubs], officers=officers)
    officer_rows = []
    for club in clubs:
        officer = users.get(club["officer_id"])
        officer_rows.append({"cells": [cell(club["name"]), cell(officer["full_name"] if officer else "Not assigned")],
                             "actions": []})
    return crud_list(request, "memberships", template="ui/memberships_admin.html", extra={
        "assign_form": form,
        "assign_url": reverse("ui:assign_officer"),
        "officer_columns": ("Club", "Officer"),
        "officer_rows": officer_rows,
    })


@require_POST
def assign_officer(request):
    denied = gate(request, ("admin",))
    if denied:
        return denied
    b = get_backend()
    clubs = b.list("clubs")
    officers = [(u["id"], person(u)) for u in b.list("users") if u["role"] == "officer"]
    form = AssignOfficerForm(request.POST, clubs=[(c["id"], c["name"]) for c in clubs], officers=officers)
    if form.is_valid():
        club = b.get("clubs", form.cleaned_data["club_id"])
        try:
            b.assign_officer(club["id"], form.cleaned_data["officer_id"])
            if form.cleaned_data["officer_id"] is None:
                messages.success(request, f"Officer removed from {club['name']}.")
            else:
                messages.success(request, f"Officer assigned to {club['name']}.")
        except BackendError as e:
            messages.error(request, e.message)
    else:
        for errors in form.errors.values():
            messages.error(request, errors[0])
    return redirect("ui:manage_memberships")


# Generic wrappers (URL kwargs choose the entity)
def entity_list(request, key):
    return crud_list(request, key)


def entity_form(request, key, obj_id=None):
    return crud_form(request, key, obj_id)


@require_POST
def entity_delete(request, key, obj_id):
    return crud_delete(request, key, obj_id)


# ------------------------------------------- placeholders for later weeks
ALL = ("student", "officer", "admin")
PLACEHOLDERS = {
    "profile": {"title": "Profile", "code": "C02", "week": 4, "roles": ALL,
                "text": "Update your name, email and password here. Your role is shown but cannot be changed."},
    "events": {"title": "Events", "code": "S03", "week": 3, "roles": ALL,
               "text": "Browse upcoming events, see places left and register."},
    "my_registrations": {"title": "My registrations", "code": "S04", "week": 3, "roles": ("student",),
                         "text": "See the events you registered for, cancel, or register again."},
    "announcements": {"title": "Announcements", "code": "S05", "week": 3, "roles": ALL,
                      "text": "Read club announcements. Officers and admins will create and edit them here."},
    "my_attendance": {"title": "My attendance", "code": "S06", "week": 4, "roles": ("student",),
                      "text": "See your attendance history for events you took part in."},
    "reports": {"title": "Reports", "code": "R01-R05", "week": 4, "roles": ("officer", "admin"),
                "text": "Five report tabs with category, date range and semester filters."},
    "event_registrations": {"title": "Event participants", "code": "O04", "week": 3, "roles": ("officer", "admin"),
                            "text": "See who registered for this event and confirm or cancel registrations."},
    "event_attendance": {"title": "Event attendance", "code": "O06", "week": 4, "roles": ("officer", "admin"),
                         "text": "Mark attendance for confirmed participants of this event."},
}


def placeholder(request, key, event_id=None):
    page = PLACEHOLDERS[key]
    denied = gate(request, page["roles"])
    if denied:
        return denied
    back_url = reverse("ui:manage_events") if event_id is not None else reverse(C.ROLE_HOME[request.ui_user["role"]])
    event = None
    if event_id is not None:
        b = get_backend()
        event = b.get("events", event_id)
        if event is None:
            raise Http404
        if not ENTITIES["events"].allowed(request, b, event):
            raise PermissionDenied
    return render(request, "ui/placeholder.html", {
        "page": page, "event": event, "back_url": back_url,
    })
