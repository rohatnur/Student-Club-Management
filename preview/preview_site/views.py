"""
Preview views: they only fill the templates with sample data.
They are NOT the backend. Nothing is stored and passwords are not checked.
"""
from functools import wraps
from datetime import date
from django.http import Http404, HttpResponseNotAllowed
from django.utils.http import url_has_allowed_host_and_scheme

from django.contrib import messages
from django.shortcuts import redirect, render

from . import sample_data as d

ROLE_USERS = {u["role"]: u for u in d.USERS[:3]}
HOME = {"student": "club_list", "officer": "my_clubs", "admin": "user_list"}


def current_user_context(request):
    return {"current_user": ROLE_USERS.get(request.session.get("role")), "preview_mode": True}


def roles(*allowed):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            role = request.session.get("role")
            if role not in ROLE_USERS:
                return redirect("login")
            if allowed and role not in allowed:
                return render(request, "403.html", status=403)
            # An officer manages only club 1 in the sample data.
            if role == "officer" and "club_id" in kwargs and request.path.startswith("/manage/") and kwargs["club_id"] != 1:
                return render(request, "403.html", status=403)
            try:
                return view(request, *args, **kwargs)
            except Http404:
                return render(request, "404.html", status=404)
        return wrapper
    return decorator


logged_in = roles()
managers = roles("officer", "admin")
admin_only = roles("admin")


def find(rows, key, value):
    row = next((r for r in rows if r[key] == value), None)
    if row is None:
        raise Http404
    return row


def _saved(request, *args, **kwargs):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    messages.info(request, "Preview mode: form submitted. No data was saved.")
    referer = request.META.get("HTTP_REFERER", "")
    return redirect(referer if url_has_allowed_host_and_scheme(referer, {request.get_host()}) else "home")


saved = logged_in(_saved)
saved_student = roles("student")(_saved)
saved_manage = managers(_saved)
saved_admin = admin_only(_saved)
saved_admin_club = admin_only(_saved)


def home(request):
    return redirect(HOME.get(request.session.get("role"), "login"))


def login(request):
    context = {"demo_accounts": [u["email"] for u in ROLE_USERS.values()]}
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        user = next((u for u in ROLE_USERS.values() if u["email"] == email), None)
        if user:
            request.session["role"] = user["role"]
            return redirect("home")
        context.update(values={"email": email}, errors={"form": "Email or password is incorrect."})
    return render(request, "auth/login.html", context)


def logout(request):
    if request.method == "POST":
        request.session.flush()
    else:
        return HttpResponseNotAllowed(["POST"])
    return redirect("login")


@logged_in
def profile(request):
    if request.method == "POST":
        return _saved(request)
    return render(request, "account/profile.html", {"profile": ROLE_USERS[request.session["role"]]})


# ---------- Browse and student screens ----------

@logged_in
def club_list(request):
    return render(request, "student/club_list.html", {"clubs": [c for c in d.CLUBS if c["status"] == "active"]})


@logged_in
def club_detail(request, club_id):
    club = find([c for c in d.CLUBS if c["status"] == "active"], "club_id", club_id)
    membership = next((m for m in d.MEMBERSHIPS if m["user_id"] == 1 and m["club_id"] == club_id), None)
    return render(request, "student/club_detail.html", {"club": club, "membership": membership})


@logged_in
def event_list(request):
    active = {c["club_id"] for c in d.CLUBS if c["status"] == "active"}
    events = [e for e in d.EVENTS if e["club_id"] in active and not e["has_started"]]
    return render(request, "student/event_list.html", {"events": events})


@logged_in
def event_detail(request, event_id):
    active = {c["club_id"] for c in d.CLUBS if c["status"] == "active"}
    event = find([e for e in d.EVENTS if e["club_id"] in active], "event_id", event_id)
    registration = next((r for r in d.MY_REGISTRATIONS
                         if r["event_id"] == event["event_id"]), None)
    return render(request, "student/event_detail.html", {"event": event, "registration": registration})


@roles("student")
def my_memberships(request):
    user_id = ROLE_USERS[request.session["role"]]["user_id"]
    return render(request, "student/memberships.html",
                  {"memberships": [m for m in d.MEMBERSHIPS if m["user_id"] == user_id]})


@roles("student")
def my_registrations(request):
    return render(request, "student/registrations.html", {"registrations": d.MY_REGISTRATIONS})


@roles("student")
def attendance_history(request):
    return render(request, "student/attendance.html", {"records": d.MY_ATTENDANCE})


@logged_in
def announcement_list(request):
    active = {c["club_id"] for c in d.CLUBS if c["status"] == "active"}
    return render(request, "student/announcements.html", {
        "announcements": [a for a in d.ANNOUNCEMENTS if a["club_id"] in active]})


# ---------- Club management (officer and administrator) ----------

def club_page(request, template, club_id, **context):
    context["club"] = find(d.CLUBS, "club_id", club_id)
    if request.method == "POST":
        return _saved(request)
    return render(request, template, context)


@roles("officer")
def my_clubs(request):
    return render(request, "manage/my_clubs.html", {"clubs": d.CLUBS[:1]})


@managers
def manage_club_edit(request, club_id):
    return club_page(request, "manage/club_edit.html", club_id)


@managers
def manage_members(request, club_id):
    rows = [m for m in d.MEMBERSHIPS if m["club_id"] == club_id]
    return club_page(request, "manage/members.html", club_id,
                     pending=[m for m in rows if m["status"] == "pending"],
                     members=[m for m in rows if m["status"] != "pending"])


@managers
def manage_events(request, club_id):
    return club_page(request, "manage/events.html", club_id,
                     events=[e for e in d.EVENTS if e["club_id"] == club_id])


@managers
def manage_event_create(request, club_id):
    return club_page(request, "manage/event_form.html", club_id, is_new=True, event={})


@managers
def manage_event_edit(request, club_id, event_id):
    return club_page(request, "manage/event_form.html", club_id, event=find([e for e in d.EVENTS if e["club_id"] == club_id], "event_id", event_id))


@managers
def manage_registrations(request, club_id, event_id):
    return club_page(request, "manage/registrations.html", club_id, event=find([e for e in d.EVENTS if e["club_id"] == club_id], "event_id", event_id),
                     registrations=[r for r in d.REGISTRATIONS if r["event_id"] == event_id], students=[u for u in d.USERS if u["role"] == "student"])


@managers
def manage_attendance(request, club_id, event_id):
    return club_page(request, "manage/attendance.html", club_id, event=find([e for e in d.EVENTS if e["club_id"] == club_id], "event_id", event_id),
                     rows=[r for r in d.REGISTRATIONS if r["status"] == "confirmed" and r["event_id"] == event_id])


@managers
def manage_announcements(request, club_id):
    return club_page(request, "manage/announcements.html", club_id,
                     announcements=[a for a in d.ANNOUNCEMENTS if a["club_id"] == club_id])


@managers
def manage_announcement_create(request, club_id):
    return club_page(request, "manage/announcement_form.html", club_id, is_new=True, announcement={})


@managers
def manage_announcement_edit(request, club_id, announcement_id):
    return club_page(request, "manage/announcement_form.html", club_id,
                     announcement=find([a for a in d.ANNOUNCEMENTS if a["club_id"] == club_id], "announcement_id", announcement_id))


# ---------- Administrator ----------

@admin_only
def user_list(request):
    return render(request, "sysadmin/users.html", {"users": d.USERS})


@admin_only
def user_create(request):
    if request.method == "POST":
        return _saved(request)
    return render(request, "sysadmin/user_form.html", {"is_new": True, "user_obj": {"role": "student"}})


@admin_only
def user_edit(request, user_id):
    if request.method == "POST":
        return _saved(request)
    return render(request, "sysadmin/user_form.html", {"user_obj": find(d.USERS, "user_id", user_id)})


@admin_only
def category_list(request):
    return render(request, "sysadmin/categories.html", {"categories": d.CATEGORIES})


@admin_only
def admin_club_list(request):
    return render(request, "sysadmin/clubs.html", {"clubs": d.CLUBS})


@admin_only
def admin_club_create(request):
    if request.method == "POST":
        return _saved(request)
    return render(request, "sysadmin/club_form.html", {"is_new": True, "club": {}, "categories": d.CATEGORIES})


@admin_only
def admin_club_edit(request, club_id):
    if request.method == "POST":
        return _saved(request)
    return render(request, "sysadmin/club_form.html",
                  {"club": find(d.CLUBS, "club_id", club_id), "categories": d.CATEGORIES})


@admin_only
def membership_list(request):
    return render(request, "sysadmin/memberships.html", {"memberships": d.MEMBERSHIPS, "users": d.USERS, "clubs": d.CLUBS})


# ---------- Reports (computed from the same demo rows) ----------

def report(request, template, rows, **context):
    context.update(rows=rows, filters=request.GET)
    return render(request, template, context)


def scoped_clubs(request):
    return d.CLUBS[:1] if request.session["role"] == "officer" else d.CLUBS


def scoped_events(request):
    ids = {c["club_id"] for c in scoped_clubs(request)}
    return [e for e in d.EVENTS if e["club_id"] in ids]


@managers
def report_memberships(request):
    category = request.GET.get("category", "")
    rows = [{"club_name": c["name"], "category_name": c["category_name"], "member_count": c["member_count"]}
            for c in scoped_clubs(request) if category in ("", str(c["category_id"]))]
    return report(request, "reports/memberships.html", rows, categories=d.CATEGORIES)


@managers
def report_places(request):
    return report(request, "reports/places.html", [e for e in scoped_events(request) if not e["has_started"]])


def date_filtered_events(request):
    try:
        start = date.fromisoformat(request.GET["from"]) if request.GET.get("from") else None
        end = date.fromisoformat(request.GET["to"]) if request.GET.get("to") else None
        if start and end and end < start:
            raise ValueError
    except ValueError:
        messages.error(request, "Choose a valid date range (end on or after start).")
        return []
    return [e for e in scoped_events(request) if
            (start is None or e["start_at"].date() >= start) and
            (end is None or e["start_at"].date() <= end)]


@managers
def report_participation(request):
    ids = {e["event_id"] for e in date_filtered_events(request)}
    counts = {}
    for r in d.REGISTRATIONS:
        if r["event_id"] in ids and r["status"] == "confirmed" and r["has_attendance"]:
            counts[r["name"]] = counts.get(r["name"], 0) + 1
    rows = [{"name": name, "attended_count": count} for name, count in sorted(counts.items())]
    return report(request, "reports/participation.html", rows)


@managers
def report_activity(request):
    events = date_filtered_events(request)
    rows = [{"club_name": c["name"], "event_count": sum(e["club_id"] == c["club_id"] for e in events)}
            for c in scoped_clubs(request)]
    return report(request, "reports/activity.html", sorted(rows, key=lambda r: -r["event_count"]))


@managers
def report_attendance(request):
    rows = [dict(e, rate=e["attended_count"] / e["confirmed_count"] * 100 if e["confirmed_count"] else None)
            for e in scoped_events(request)]
    return report(request, "reports/attendance.html", rows)
