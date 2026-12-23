"""Made-up sample records, shaped like the rows the backend will pass to the templates."""
from datetime import datetime, timedelta

_today = datetime.now().replace(minute=0, second=0, microsecond=0)


def at(days, hour=18):
    return (_today + timedelta(days=days)).replace(hour=hour)


USERS = [
    {"user_id": 1, "name": "Elif Yilmaz", "email": "student@example.edu", "role": "student", "can_delete": False},
    {"user_id": 2, "name": "Mert Kaya", "email": "officer@example.edu", "role": "officer", "can_delete": False},
    {"user_id": 3, "name": "Deniz Arslan", "email": "admin@example.edu", "role": "admin", "can_delete": False},
    {"user_id": 4, "name": "Can Demir", "email": "can.demir@example.edu", "role": "student", "can_delete": False},
    {"user_id": 5, "name": "Zeynep Sahin", "email": "zeynep.sahin@example.edu", "role": "student", "can_delete": True},
]

CATEGORIES = [
    {"category_id": 1, "name": "Technology", "club_count": 1},
    {"category_id": 2, "name": "Arts", "club_count": 2},
    {"category_id": 3, "name": "Sports", "club_count": 1},
    {"category_id": 4, "name": "Science", "club_count": 0},
]

CLUBS = [
    {"club_id": 1, "category_id": 1, "category_name": "Technology", "name": "Software Development Club", "status": "active",
     "description": "Weekly coding sessions, small team projects and talks from developers working in the field. All levels are welcome.",
     "member_count": 2, "pending_count": 1, "can_delete": False},
    {"club_id": 2, "category_id": 2, "category_name": "Arts", "name": "Photography Club", "status": "active",
     "description": "Photo walks around the city, editing workshops and an end-of-term exhibition.",
     "member_count": 1, "pending_count": 0, "can_delete": False},
    {"club_id": 3, "category_id": 3, "category_name": "Sports", "name": "Hiking Club", "status": "active",
     "description": "Day hikes on weekends and one camping trip each semester.",
     "member_count": 0, "pending_count": 0, "can_delete": False},
    {"club_id": 4, "category_id": 2, "category_name": "Arts", "name": "Theatre Society", "status": "inactive",
     "description": "Rehearsals and stage productions.", "member_count": 0, "pending_count": 0, "can_delete": True},
]


def _event(event_id, club_id, title, days, hour, capacity, confirmed, my_status=None):
    return {"event_id": event_id, "club_id": club_id, "club_name": CLUBS[club_id - 1]["name"], "title": title,
            "start_at": at(days, hour), "end_at": at(days, hour + 2), "capacity": capacity,
            "confirmed_count": confirmed, "places_left": capacity - confirmed, "my_status": my_status,
            "has_started": days < 0, "can_delete": confirmed == 0}


EVENTS = [
    _event(1, 1, "Git and GitHub Workshop", 3, 17, 30, 18, "confirmed"),
    _event(2, 2, "Night Photography Walk", 6, 19, 1, 1),
    _event(3, 3, "Winter Forest Hike", 12, 9, 25, 9, "cancelled"),
    _event(4, 1, "Project Demo Evening", 20, 18, 60, 0),
    _event(5, 1, "Intro to Python Meetup", -21, 17, 20, 2),
    _event(6, 2, "Photo Basics", -14, 17, 12, 1),
]

MEMBERSHIPS = [
    {"membership_id": 1, "user_id": 1, "club_id": 1, "membership_role": "member", "status": "approved", "joined_at": at(-60)},
    {"membership_id": 2, "user_id": 1, "club_id": 2, "membership_role": "member", "status": "pending", "joined_at": at(-2)},
    {"membership_id": 3, "user_id": 2, "club_id": 1, "membership_role": "officer", "status": "approved", "joined_at": at(-200)},
    {"membership_id": 4, "user_id": 4, "club_id": 1, "membership_role": "member", "status": "pending", "joined_at": at(-1)},
    {"membership_id": 5, "user_id": 5, "club_id": 2, "membership_role": "member", "status": "withdrawn", "joined_at": at(-30)},
]
for _m in MEMBERSHIPS:
    _u = USERS[_m["user_id"] - 1]
    _m.update(name=_u["name"], email=_u["email"], user_role=_u["role"], club_name=CLUBS[_m["club_id"] - 1]["name"])

ANNOUNCEMENTS = [
    {"announcement_id": 1, "club_id": 1, "club_name": CLUBS[0]["name"], "author_name": "Mert Kaya", "published_at": at(-1),
     "title": "Bring your laptop to the workshop",
     "content": "Please install Git before you arrive. We will help anyone who gets stuck during the first ten minutes."},
    {"announcement_id": 2, "club_id": 2, "club_name": CLUBS[1]["name"], "author_name": "Deniz Arslan", "published_at": at(-4),
     "title": "Exhibition photos due soon",
     "content": "Send up to three photos for the end-of-term exhibition."},
]

# Preview-only rows; no database writes or new schema.
def _registration(rid, eid, uid, status="confirmed", attended_at=None):
    u = USERS[uid - 1]
    return {"registration_id": rid, "event_id": eid, "user_id": uid,
            "name": u["name"], "email": u["email"], "status": status,
            "registered_at": at(-30), "has_attendance": attended_at is not None,
            "attendance_id": rid if attended_at is not None else None,
            "attended_at": attended_at}

REGISTRATIONS = [
    _registration(1, 1, 1),
    _registration(2, 1, 4),
    _registration(3, 1, 5, "cancelled"),
    _registration(4, 3, 1, "cancelled"),
    _registration(5, 2, 4),
    _registration(6, 5, 1, attended_at=at(-21, 17)),
    _registration(7, 5, 4),
    _registration(8, 6, 5, attended_at=at(-14, 17)),
]
for club in CLUBS:
    club_rows = [m for m in MEMBERSHIPS if m["club_id"] == club["club_id"]]
    club["member_count"] = sum(m["status"] == "approved" for m in club_rows)
    club["pending_count"] = sum(m["status"] == "pending" for m in club_rows)
    club["can_delete"] = not (club_rows or any(e["club_id"] == club["club_id"] for e in EVENTS)
                              or any(a["club_id"] == club["club_id"] for a in ANNOUNCEMENTS))
for user in USERS:
    user["can_delete"] = not (any(m["user_id"] == user["user_id"] for m in MEMBERSHIPS)
                              or any(r["user_id"] == user["user_id"] for r in REGISTRATIONS)
                              or any(a["author_name"] == user["name"] for a in ANNOUNCEMENTS))
# An unreferenced account demonstrates the restricted-delete control.
USERS.append({"user_id": 6, "name": "Aylin Arslan", "email": "aylin@example.edu", "role": "student", "can_delete": True})
for event in EVENTS:
    rr = [r for r in REGISTRATIONS if r["event_id"] == event["event_id"]]
    event["confirmed_count"] = sum(r["status"] == "confirmed" for r in rr)
    event["cancelled_count"] = sum(r["status"] == "cancelled" for r in rr)
    event["attended_count"] = sum(r["status"] == "confirmed" and r["has_attendance"] for r in rr)
    event["places_left"] = event["capacity"] - event["confirmed_count"]
    event["has_started"] = event["start_at"] <= datetime.now()
    event["can_delete"] = not rr

MY_REGISTRATIONS = []
MY_ATTENDANCE = []
for r in REGISTRATIONS:
    if r["user_id"] != 1:
        continue
    e = next(e for e in EVENTS if e["event_id"] == r["event_id"])
    MY_REGISTRATIONS.append(dict(r, event_title=e["title"], start_at=e["start_at"],
        can_cancel=r["status"] == "confirmed" and not r["has_attendance"] and not e["has_started"],
        can_register_again=r["status"] == "cancelled" and not e["has_started"] and e["places_left"] > 0))
    if r["has_attendance"]:
        MY_ATTENDANCE.append(dict(event_id=e["event_id"], event_title=e["title"],
                                  start_at=e["start_at"], attended_at=r["attended_at"]))
