"""
Data layer used by every UI screen.

Views never touch storage directly: they call `get_backend()`.
  * MockBackend   - in-memory data, mirrors the DB rules (UNIQUE, CHECK, FK/RESTRICT)
                    so the UI behaves like the real thing (FE-02, FE-03, FE-04).
  * DjangoBackend - skeleton for the real Backend views / SQL tables (FE-05).
                    Same method names; fill it in as BE-04..06 become ready,
                    one table at a time, then switch UI_DATA_BACKEND.

Every rule violation raises BackendError(message, field). Views turn that into
a field error or a flash message, so a constraint failure shows as a readable
UI message (never a raw database error).
"""
import copy
import datetime

from django.conf import settings
from django.utils.module_loading import import_string

from . import constants as C


class BackendError(Exception):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.message = message
        self.field = field


# (child_table, fk_column, singular, plural) - what blocks a delete (FK RESTRICT)
REFERENCES = {
    "users": [
        ("memberships", "user_id", "membership", "memberships"),
        ("registrations", "user_id", "event registration", "event registrations"),
        ("clubs", "officer_id", "club assignment", "club assignments"),
    ],
    "categories": [("clubs", "category_id", "club", "clubs")],
    "clubs": [
        ("memberships", "club_id", "membership", "memberships"),
        ("events", "club_id", "event", "events"),
        ("announcements", "club_id", "announcement", "announcements"),
    ],
    "events": [("registrations", "event_id", "registration", "registrations")],
    "memberships": [],
}

# (columns, field to attach the error to, message)
UNIQUE = {
    "users": [(("email",), "email", "A user with this email already exists.")],
    "categories": [(("name",), "name", "A category with this name already exists.")],
    "clubs": [(("name",), "name", "A club with this name already exists.")],
    "memberships": [
        (("user_id", "club_id"), None,
         "This student already has a membership record for this club. Edit the existing record instead."),
    ],
}

FOREIGN_KEYS = {
    "clubs": {"category_id": ("categories", "Select an existing category."),
              "officer_id": ("users", "Select an existing officer.")},
    "memberships": {"user_id": ("users", "Select an existing student."),
                    "club_id": ("clubs", "Select an existing club.")},
    "events": {"club_id": ("clubs", "Select an existing club.")},
}

LIMITS = {
    ("users", "full_name"): (C.NAME_MAX, "Full name"),
    ("users", "email"): (C.EMAIL_MAX, "Email"),
    ("categories", "name"): (C.NAME_MAX, "Name"),
    ("clubs", "name"): (C.NAME_MAX, "Name"),
    ("events", "title"): (C.TITLE_MAX, "Title"),
    ("events", "location"): (C.LOCATION_MAX, "Location"),
}

ENUMS = {
    ("users", "role"): [v for v, _ in C.ROLES],
    ("memberships", "status"): [v for v, _ in C.MEMBERSHIP_STATUSES],
    ("clubs", "status"): [v for v, _ in C.CLUB_STATUSES],
}


class MockBackend:
    """In-memory stand-in for the database. State lives per process."""

    def __init__(self):
        self.reset()

    # ------------------------------------------------------------------ seed
    def reset(self):
        d = datetime.date
        self._t = {
            "users": {
                1: {"id": 1, "full_name": "Selin Aydin", "email": "admin@club.test", "role": "admin"},
                2: {"id": 2, "full_name": "Mert Kaya", "email": "officer1@club.test", "role": "officer"},
                3: {"id": 3, "full_name": "Elif Demir", "email": "officer2@club.test", "role": "officer"},
                4: {"id": 4, "full_name": "Can Yildiz", "email": "student1@club.test", "role": "student"},
                5: {"id": 5, "full_name": "Ayse Korkmaz", "email": "student2@club.test", "role": "student"},
                6: {"id": 6, "full_name": "Burak Sahin", "email": "student3@club.test", "role": "student"},
                7: {"id": 7, "full_name": "Deniz Acar", "email": "student4@club.test", "role": "student"},
            },
            "categories": {
                1: {"id": 1, "name": "Technology"},
                2: {"id": 2, "name": "Arts"},
                3: {"id": 3, "name": "Sports"},
                4: {"id": 4, "name": "Academic"},
                5: {"id": 5, "name": "Community service"},
            },
            "clubs": {
                1: {"id": 1, "name": "Robotics Club", "category_id": 1, "officer_id": 2, "status": "active",
                    "description": "Build and program small robots, and enter the campus robotics showcase."},
                2: {"id": 2, "name": "Photography Club", "category_id": 2, "officer_id": 3, "status": "active",
                    "description": "Weekly photo walks, editing workshops and an end-of-term exhibition."},
                3: {"id": 3, "name": "Chess Club", "category_id": 4, "officer_id": None, "status": "active",
                    "description": "Casual games every Thursday and a yearly rapid tournament."},
                4: {"id": 4, "name": "Basketball Club", "category_id": 3, "officer_id": None, "status": "inactive",
                    "description": "Paused this semester while the court is being renovated."},
            },
            "memberships": {
                1: {"id": 1, "user_id": 4, "club_id": 1, "status": "active"},
                2: {"id": 2, "user_id": 5, "club_id": 1, "status": "pending"},
                3: {"id": 3, "user_id": 6, "club_id": 1, "status": "pending"},
                4: {"id": 4, "user_id": 4, "club_id": 2, "status": "pending"},
                5: {"id": 5, "user_id": 5, "club_id": 2, "status": "rejected"},
                6: {"id": 6, "user_id": 6, "club_id": 2, "status": "withdrawn"},
            },
            "events": {
                1: {"id": 1, "club_id": 1, "title": "Intro to Arduino", "description": "Bring a laptop.",
                    "event_date": d(2027, 1, 12), "location": "Engineering Lab 2", "capacity": 30},
                2: {"id": 2, "club_id": 2, "title": "Campus photo walk", "description": "",
                    "event_date": d(2027, 1, 20), "location": "Main Library entrance", "capacity": 15},
                3: {"id": 3, "club_id": 1, "title": "Robot soccer day", "description": "",
                    "event_date": d(2027, 2, 3), "location": "Sports Hall", "capacity": 20},
            },
            # Not shown in Week 2 screens; they exist so FK/RESTRICT behaves like the DB.
            "registrations": {1: {"id": 1, "event_id": 1, "user_id": 4, "status": "confirmed"}},
            "announcements": {1: {"id": 1, "club_id": 3, "title": "Season opener", "content": "First meeting on Thursday."}},
        }
        self._next = {t: (max(rows) + 1 if rows else 1) for t, rows in self._t.items()}
        # Mock-only credentials. Never shown anywhere in the UI.
        self._passwords = {uid: "Password1" for uid in self._t["users"]}

    # ------------------------------------------------------------------ auth
    def authenticate(self, email, password):
        email = (email or "").strip().lower()
        for user in self._t["users"].values():
            if user["email"].lower() == email and self._passwords.get(user["id"]) == password:
                return copy.deepcopy(user)
        return None

    # --------------------------------------------------------------- generic
    def list(self, table):
        return [copy.deepcopy(r) for r in sorted(self._t[table].values(), key=lambda r: r["id"])]

    def get(self, table, row_id):
        row = self._t[table].get(row_id)
        return copy.deepcopy(row) if row else None

    def get_user(self, user_id):
        return self.get("users", user_id)

    def create(self, table, data):
        data = dict(data)
        password = data.pop("password", None)
        self._validate(table, data, None)
        row_id = self._next[table]
        self._next[table] += 1
        row = {"id": row_id, **data}
        self._t[table][row_id] = row
        if table == "users":
            self._passwords[row_id] = password
        return copy.deepcopy(row)

    def update(self, table, row_id, data):
        row = self._t[table].get(row_id)
        if row is None:
            raise BackendError("This record no longer exists.")
        data = dict(data)
        password = data.pop("password", None)
        merged = {k: v for k, v in {**row, **data}.items() if k != "id"}
        self._validate(table, merged, row_id)
        row.update(merged)
        if table == "users" and password:
            self._passwords[row_id] = password
        return copy.deepcopy(row)

    def usage(self, table, row_id):
        """Human text of what still references this row ('' = free to delete)."""
        parts = []
        for child, fk, singular, plural in REFERENCES.get(table, []):
            n = sum(1 for r in self._t[child].values() if r.get(fk) == row_id)
            if n:
                parts.append(f"{n} {singular if n == 1 else plural}")
        return ", ".join(parts)

    def delete(self, table, row_id):
        if row_id not in self._t[table]:
            raise BackendError("This record no longer exists.")
        used = self.usage(table, row_id)
        if used:
            raise BackendError(f"Cannot delete: still used by {used}. Remove or reassign those records first.")
        del self._t[table][row_id]
        if table == "users":
            self._passwords.pop(row_id, None)

    # ----------------------------------------------------------- validation
    def _validate(self, table, data, exclude_id):
        for (t, field), (limit, label) in LIMITS.items():
            if t == table and field in data and data[field] is not None and len(str(data[field])) > limit:
                raise BackendError(f"{label} can be at most {limit} characters.", field)
        for (t, field), allowed in ENUMS.items():
            if t == table and field in data and data[field] not in allowed:
                raise BackendError(f"{field.replace('_', ' ').capitalize()} must be one of: {', '.join(allowed)}.", field)
        if table == "events":
            cap = data.get("capacity")
            if not isinstance(cap, int) or cap <= 0:
                raise BackendError("Capacity must be a whole number greater than 0.", "capacity")
        for field, (target, message) in FOREIGN_KEYS.get(table, {}).items():
            value = data.get(field)
            if value is not None and value not in self._t[target]:
                raise BackendError(message, field)
        for columns, field, message in UNIQUE.get(table, []):
            key = tuple(_norm(data.get(c)) for c in columns)
            for other in self._t[table].values():
                if other["id"] != exclude_id and tuple(_norm(other.get(c)) for c in columns) == key:
                    raise BackendError(message, field)

    # ----------------------------------------------------------------- clubs
    def clubs_of_officer(self, user_id):
        return [c for c in self.list("clubs") if c["officer_id"] == user_id]

    def assign_officer(self, club_id, user_id):
        if user_id is not None:
            user = self.get("users", user_id)
            if user is None or user["role"] != "officer":
                raise BackendError("Only users with the officer role can be assigned.", "officer_id")
        return self.update("clubs", club_id, {"officer_id": user_id})

    # ----------------------------------------------------------- memberships
    def list_memberships(self, user_id=None, club_id=None, status=None):
        return [
            m for m in self.list("memberships")
            if (user_id is None or m["user_id"] == user_id)
            and (club_id is None or m["club_id"] == club_id)
            and (status is None or m["status"] == status)
        ]

    def find_membership(self, user_id, club_id):
        found = self.list_memberships(user_id=user_id, club_id=club_id)
        return found[0] if found else None

    def apply_to_club(self, user_id, club_id):
        club = self.get("clubs", club_id)
        if club is None or club["status"] != "active":
            raise BackendError("This club is not accepting applications.")
        if self.find_membership(user_id, club_id):
            raise BackendError("You already have a membership record for this club. "
                               "If you withdrew or were rejected, use Reapply.")
        return self.create("memberships", {"user_id": user_id, "club_id": club_id, "status": "pending"})

    def withdraw_membership(self, membership_id):
        return self._move(membership_id, {"pending", "active"}, "withdrawn",
                          "Only pending or active memberships can be withdrawn.")

    def reapply_membership(self, membership_id):
        m = self._t["memberships"].get(membership_id)
        club = self._t["clubs"].get(m["club_id"]) if m else None
        if club is not None and club["status"] != "active":
            raise BackendError("This club is not accepting applications.")
        return self._move(membership_id, {"withdrawn", "rejected"}, "pending",
                          "Only withdrawn or rejected memberships can be reapplied.")

    def decide_membership(self, membership_id, decision):
        if decision not in ("active", "rejected"):
            raise BackendError("Decision must be approve or reject.")
        return self._move(membership_id, {"pending"}, decision,
                          "This application was already decided.")

    def _move(self, membership_id, allowed_from, new_status, error):
        m = self._t["memberships"].get(membership_id)
        if m is None:
            raise BackendError("This membership no longer exists.")
        if m["status"] not in allowed_from:
            raise BackendError(error)
        m["status"] = new_status
        return copy.deepcopy(m)


class DjangoBackend:
    """
    FE-05 skeleton - the real data layer.

    Implement the same public methods as MockBackend, one table at a time,
    by calling the Backend team's views/services (BE-04..06) or the SQL tables
    named in 01_schema_updated.sql. Translate database errors into BackendError
    so the UI keeps showing readable messages:

        UNIQUE violation       -> BackendError("A user with this email already exists.", "email")
        CHECK violation        -> BackendError("Capacity must be greater than 0.", "capacity")
        FK RESTRICT on delete  -> BackendError("Cannot delete: still used by ...")

    Methods the UI calls: authenticate, get_user, list, get, create, update,
    delete, usage, clubs_of_officer, assign_officer, list_memberships,
    find_membership, apply_to_club, withdraw_membership, reapply_membership,
    decide_membership.
    """

    def __getattr__(self, name):
        raise NotImplementedError(
            f"DjangoBackend.{name} is not connected yet. Keep UI_DATA_BACKEND on "
            "ui.services.MockBackend until the Backend view for it is ready."
        )


def _norm(value):
    return value.strip().lower() if isinstance(value, str) else value


_backend = None


def get_backend():
    global _backend
    if _backend is None:
        _backend = import_string(settings.UI_DATA_BACKEND)()
    return _backend
