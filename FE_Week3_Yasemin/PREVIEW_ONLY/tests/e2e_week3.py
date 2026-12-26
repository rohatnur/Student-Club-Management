"""End-to-end check of the Week 3 frontend on real PostgreSQL (Django test client, no mocks)."""
import os, re, sys
sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django; django.setup()
from django.test import Client
from django.db import connection
from clubs.models import User, Event, EventRegistration, Announcement, Attendance

PASSWORD = "Demo1234"
fails, passes = [], 0

def check(cond, label):
    global passes
    if cond: passes += 1
    else: fails.append(label); print("FAIL:", label)

def login(email, **kw):
    c = Client(**kw)
    r = c.post("/login/", {"email": email, "password": PASSWORD})
    assert r.status_code == 302, (email, r.status_code)
    return c

def html(r): return r.content.decode()

def clean(h, label):
    bad = [t for t in ("{{", "{%", ">None<", "None ·", "· None", "Traceback") if t in h]
    check(not bad, f"{label}: leaked {bad}")

def regs(event_id, status=None):
    q = EventRegistration.objects.filter(event_id=event_id)
    return q.filter(status=status) if status else q

student_emails = list(User.objects.filter(role="student").order_by("user_id").values_list("email", flat=True))
# students with no registration for events 17 and 20
free = [e for e in student_emails if not EventRegistration.objects.filter(user__email=e, event_id__in=[16, 17, 20]).exists()]
s1, s2, s3 = free[0], free[1], free[2]
officer1, officer2, admin = "officer1@example.com", "officer2@example.com", "admin@example.com"

# ---------- 1. every page renders for every role ----------
S = login(s1); O = login(officer1); A = login(admin)
pages = {
  "student": (S, ["/clubs/", "/clubs/1/", "/events/", "/events/20/", "/events/16/", "/events/15/", "/registrations/", "/memberships/", "/profile/"]),
  "officer": (O, ["/manage/clubs/", "/manage/events/", "/manage/clubs/1/events/", "/manage/clubs/1/events/20/registrations/",
                  "/manage/clubs/1/events/1/registrations/", "/manage/clubs/1/announcements/", "/manage/clubs/1/announcements/new/",
                  "/manage/clubs/1/members/", "/manage/clubs/1/", "/clubs/1/", "/events/", "/profile/"]),
  "admin": (A, ["/admin/users/", "/admin/clubs/", "/manage/events/", "/manage/clubs/16/events/16/registrations/", "/manage/clubs/2/announcements/",
                "/manage/clubs/2/announcements/new/", "/clubs/2/", "/events/"]),
}
for role, (c, urls) in pages.items():
    for u in urls:
        r = c.get(u); check(r.status_code == 200, f"{role} GET {u} -> {r.status_code}")
        if r.status_code == 200: clean(html(r), f"{role} {u}")

# nav has the new student item, tabs have Announcements
h = html(S.get("/events/"))
check('href="/registrations/"' in h and "My registrations" in h, "student nav has My registrations")
h = html(O.get("/manage/clubs/1/events/"))
check(">Announcements</a>" in h, "club tabs have Announcements")
check(h.count("Registrations</a>") >= 1, "events table has Registrations button")

# nav / tab highlight on the new pages
h = html(O.get("/manage/clubs/1/events/20/registrations/"))
check(re.search(r'<a href="/manage/clubs/1/events/" aria-current="page">Events</a>', h) is not None, "Events tab highlighted on registrations page")
check(re.search(r'href="/manage/events/" aria-current="page">Manage events', h) is not None, "officer nav highlighted on registrations page")
h = html(O.get("/manage/clubs/1/announcements/"))
check(re.search(r'announcements/" aria-current="page">Announcements', h) is not None, "Announcements tab highlighted")
check(re.search(r'href="/manage/clubs/" aria-current="page">My clubs', h) is not None, "officer My clubs highlighted on announcements")
h = html(S.get("/registrations/"))
check(re.search(r'href="/registrations/" aria-current="page">My registrations', h) is not None, "student nav highlighted on My registrations")

h = html(S.get("/events/"))
check("Register here, or open an event for its details." in h, "student event list subtitle")
check("Open an event to see its date and capacity." in html(O.get("/events/")), "officer event list subtitle unchanged")

# ---------- 2. student register / cancel / register again (event 20, empty) ----------
before = regs(20, "confirmed").count()
h = html(S.get("/events/20/"))
check("Register</button>" in h and "Cancel registration" not in h, "event 20: Register shown")
check("<strong>20</strong> of 20 places left" in h, "event 20 shows 20 of 20 places left")
r = S.post("/events/20/register/", follow=True); h = html(r)
check(regs(20, "confirmed").filter(user__email=s1).exists(), "register created a confirmed row")
check("You are registered for this event." in h, "success message after register")
check("Cancel registration" in h and "Register</button>" not in h, "after register: Cancel button only")
check("<strong>19</strong> of 20 places left" in h, "places left decreased to 19")
check('badge-confirmed' in h, "confirmed badge shown")
h = html(S.get("/events/"))
check(re.search(r"Coding Meetup.*?badge-confirmed", h, re.S) is not None, "list ticket shows own confirmed badge")
check("Cancel</button>" in h, "list ticket has Cancel button for registered event")
check('data-confirm="Cancel your registration for this event?"' in h, "cancel button asks for confirmation")
reg = regs(20).get(user__email=s1)
r = S.post(f"/registrations/{reg.pk}/cancel/", follow=True); h = html(r)
check(regs(20).get(user__email=s1).status == "cancelled", "cancel set status cancelled")
check("Your registration was cancelled." in h and "Register again" in h, "after cancel: message and Register again")
check("<strong>20</strong> of 20 places left" in h, "places left back to 20")
r = S.post("/events/20/register/", follow=True)
check(regs(20).get(user__email=s1).status == "confirmed" and regs(20).filter(user__email=s1).count() == 1, "register again re-confirms the same row (no duplicate)")
r = S.post("/events/20/register/", follow=True)
check("You are already registered for this event." in html(r), "double register message")

# ---------- 3. full event 16 and last place event 17 ----------
h = html(S.get("/events/16/"))
check("This event is full." in h and "Register</button>" not in h, "event 16 full: no Register, clear message")
check("Full</strong>, 2 places taken" in h, "event 16 seats text full")
n = regs(16, "confirmed").count()
r = S.post("/events/16/register/", follow=True)
check("This event is full." in html(r) and regs(16, "confirmed").count() == n, "POST register on full event refused, count unchanged")
S2 = login(s2); S3 = login(s3)
check("Register</button>" in html(S2.get("/events/17/")), "event 17: register offered (1 place left)")
S2.post("/events/17/register/")
r = S3.post("/events/17/register/", follow=True)
check(regs(17, "confirmed").count() == 2 and "This event is full." in html(r), "second student refused when last place is taken")
check("Register</button>" not in html(S3.get("/events/17/")), "event 17 now full for student 3")

# ---------- 4. past event ----------
h = html(S.get("/events/15/"))
check("registration is closed" in h and "Register</button>" not in h, "past event: closed message, no button")
n = regs(15).count()
S.post("/events/15/register/")
check(regs(15).count() == n, "POST register on past event does nothing")

# ---------- 5. my registrations ----------
h = html(S.get("/registrations/"))
check("Coding Meetup" in h and "Cancel</button>" in h, "my registrations lists event with Cancel")
check('name="next" value="registrations"' in h, "my registrations posts next=registrations")
reg = regs(20).get(user__email=s1)
r = S.post(f"/registrations/{reg.pk}/cancel/", {"next": "registrations"})
check(r.status_code == 302 and r["Location"].endswith("/registrations/"), "cancel from My registrations returns to the list")
h = html(S.get("/registrations/"))
check("Register again" in h and "Cancelled" in h, "cancelled row shows Register again")
# another student's registration cannot be cancelled
other = regs(17).get(user__email=s2)
r = S.post(f"/registrations/{other.pk}/cancel/")
check(r.status_code == 404 and regs(17).get(user__email=s2).status == "confirmed", "cannot cancel another student's registration")
# attended row (seed): find a student that has attendance
att = Attendance.objects.select_related("registration__user", "registration__event").first()
SA = login(att.registration.user.email)
h = html(SA.get("/registrations/"))
check("Attended" in h, "attended registration shows Attended")
empty_student = [e for e in student_emails if not EventRegistration.objects.filter(user__email=e).exists()]
if empty_student:
    h = html(login(empty_student[0]).get("/registrations/"))
    check("You have not registered for any event yet." in h, "empty state for My registrations")

# ---------- 6. officer / admin registrations ----------
S.post("/events/20/register/")  # student 1 is registered again, so the officer page has a confirmed row
h = html(O.get("/manage/clubs/1/events/20/registrations/"))
check("Add a registration" not in h, "officer does not see the admin create form")
check("Cancel</button>" in h and "Delete</button>" not in h, "officer: Cancel, no Delete")
check(re.search(r"<strong>1 / 20</strong><span>Confirmed", h) is not None, "counter shows 1 / 20 confirmed")
check(re.search(r"<strong>19</strong><span>Places left", h) is not None, "counter shows 19 places left")
reg = regs(20).get(user__email=s1)
r = O.post(f"/manage/clubs/1/events/20/registrations/{reg.pk}/update/", {"status": "cancelled"}, follow=True)
check(regs(20).get(user__email=s1).status == "cancelled" and "Registration updated." in html(r), "officer cancels a registration")
h = html(r)
check("Confirm again" in h, "cancelled row offers Confirm again")
O.post(f"/manage/clubs/1/events/20/registrations/{reg.pk}/update/", {"status": "confirmed"})
check(regs(20).get(user__email=s1).status == "confirmed", "officer confirms again")
check(O.post(f"/manage/clubs/1/events/20/registrations/{reg.pk}/update/", {"status": "hacked"}).status_code == 403, "bad status value refused")
# officer of another club
O2 = login(officer2)
check(O2.get("/manage/clubs/1/events/20/registrations/").status_code == 404, "other club's officer gets 404 on registrations")
check(O2.post(f"/manage/clubs/1/events/20/registrations/{reg.pk}/update/", {"status": "cancelled"}).status_code == 404, "other club's officer cannot update")
check(S.get("/manage/clubs/1/events/20/registrations/").status_code == 403, "student gets 403 on manage registrations")
check(O.post(f"/manage/clubs/1/events/20/registrations/{reg.pk}/delete/").status_code == 403, "officer cannot delete a registration")
# admin
h = html(A.get("/manage/clubs/1/events/20/registrations/"))
check("Add a registration" in h and "Create registration" in h and "Delete</button>" in h, "admin sees create form and Delete")
new_student = [e for e in student_emails if e not in (s1, s2, s3)][0]
uid = User.objects.get(email=new_student).pk
r = A.post("/manage/clubs/1/events/20/registrations/new/", {"user_id": uid}, follow=True)
check(regs(20).filter(user_id=uid).exists() and "Registration created." in html(r), "admin creates a registration")
r = A.post("/manage/clubs/1/events/20/registrations/new/", {"user_id": uid}, follow=True)
check(regs(20).filter(user_id=uid).count() == 1, "admin duplicate create does not add a second row")
r = A.post("/manage/clubs/1/events/20/registrations/new/", {"user_id": ""}, follow=True)
check("Choose a student." in html(r), "admin create without a student: message")
rid = regs(20).get(user_id=uid).pk
r = A.post(f"/manage/clubs/1/events/20/registrations/{rid}/delete/", follow=True)
check(not regs(20).filter(pk=rid).exists() and "Registration deleted." in html(r), "admin deletes a registration")
h = html(A.get("/manage/clubs/16/events/16/registrations/"))
check(re.search(r"<strong>2 / 2</strong><span>Confirmed", h) is not None and re.search(r"<strong>0</strong><span>Places left", h) is not None, "full event counters on admin page")
# attended rows can't be cancelled/deleted (preview rule) -> row shows a dash
ev = att.registration.event
h = html(A.get(f"/manage/clubs/{ev.club_id}/events/{ev.pk}/registrations/"))
check("Attended" in h, "registrations page shows Attended")

# ---------- 7. announcements ----------
n0 = Announcement.objects.filter(club_id=1).count()
r = O.post("/manage/clubs/1/announcements/new/", {"title": "", "content": ""})
h = html(r)
check(r.status_code == 200 and h.count('class="field-error"') >= 2, "empty announcement: two field errors rendered")
check(re.search(r'data-field="title">[^<]*required', h) is not None, "title error text present")
r = O.post("/manage/clubs/1/announcements/new/", {"title": "Meetup <b>moved</b>", "content": "Line one\nLine two & <script>alert(1)</script>"}, follow=True)
h = html(r)
check(Announcement.objects.filter(club_id=1).count() == n0 + 1, "announcement saved")
a = Announcement.objects.filter(club_id=1).order_by("-announcement_id").first()
check(a.author.email == officer1, "author is the signed-in officer (not chosen)")
check("Announcement published." in h, "success message after publish")
check("&lt;script&gt;" in h and "<script>alert" not in h and "&lt;b&gt;moved" in h, "announcement text is HTML-escaped")
check("Line one<br>Line two" in h, "line breaks preserved")
check("Edit</a>" in h and 'data-confirm="Delete this announcement?"' in h, "list has Edit and confirmed Delete")
h = html(S.get("/clubs/1/"))
check("Meetup" in h and "Deniz Kaya" in h, "student sees the new announcement with author on club page")
h = html(O.get(f"/manage/clubs/1/announcements/{a.pk}/edit/"))
check('value="Meetup &lt;b&gt;moved&lt;/b&gt;"' in h and "Save changes" in h, "edit form prefilled and escaped")
r = O.post(f"/manage/clubs/1/announcements/{a.pk}/edit/", {"title": "Meetup moved", "content": "Room 5"}, follow=True)
a.refresh_from_db()
check(a.title == "Meetup moved" and "Announcement updated." in html(r), "announcement edited")
check(O2.get(f"/manage/clubs/1/announcements/{a.pk}/edit/").status_code == 404, "other club's officer cannot edit")
check(O2.post(f"/manage/clubs/1/announcements/{a.pk}/delete/").status_code == 404, "other club's officer cannot delete")
check(S.get("/manage/clubs/1/announcements/").status_code == 403, "student gets 403 on announcements manage")
r = A.post(f"/manage/clubs/1/announcements/{a.pk}/delete/", follow=True)
check(not Announcement.objects.filter(pk=a.pk).exists() and "Announcement deleted." in html(r), "admin deletes announcement")
h = html(O.get("/manage/clubs/2/announcements/")) if False else html(O2.get("/manage/clubs/2/announcements/"))
check("Announcements" in h, "officer 2 own club announcements page")
# empty state: club with no announcements
empty_club = [c for c in range(1, 20) if not Announcement.objects.filter(club_id=c).exists()]
if empty_club:
    c = empty_club[0]
    h = html(A.get(f"/manage/clubs/{c}/announcements/")); check("No announcements yet." in h, "empty state in manage list")
    h = html(S.get(f"/clubs/{c}/")); check("No announcements yet." in h, "empty state on club page")

# ---------- 8. CSRF ----------
def strict_login(email):
    c = Client(enforce_csrf_checks=True)
    page = c.get("/login/")
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html(page)).group(1)
    r = c.post("/login/", {"email": email, "password": PASSWORD, "csrfmiddlewaretoken": token})
    assert r.status_code == 302, r.status_code
    return c
check(strict_login(s1).post("/events/20/register/").status_code == 403, "register without CSRF token is refused")
check(strict_login(officer1).post("/manage/clubs/1/announcements/new/", {"title": "x", "content": "y"}).status_code == 403, "announcement without CSRF token is refused")
check(strict_login(s1).post("/registrations/1/cancel/").status_code == 403, "cancel without CSRF token is refused")
for u, c in (("/events/20/", S), ("/manage/clubs/1/announcements/new/", O), ("/manage/clubs/1/events/20/registrations/", A), ("/registrations/", S)):
    check("csrfmiddlewaretoken" in html(c.get(u)), f"{u} has a CSRF token in its forms")

# ---------- 9. forms that change data are POST-only and marked data-once ----------
for u, c in (("/events/20/", S), ("/manage/clubs/1/events/20/registrations/", A), ("/registrations/", S)):
    h = html(c.get(u))
    forms = re.findall(r"<form[^>]*>", h)
    bad = [f for f in forms if 'action="/logout/"' not in f and "data-once" not in f]
    check(not bad, f"{u}: every form is data-once ({bad[:1]})")
    check(all('method="post"' in f for f in forms), f"{u}: every form is POST")

print(f"\nPASSED {passes}   FAILED {len(fails)}")
sys.exit(1 if fails else 0)
