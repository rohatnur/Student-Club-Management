"""Limits and choices that mirror the SQL schema (single source of truth).

If 01_schema_updated.sql differs, change the value here once.
"""

NAME_MAX = 100        # users.full_name, categories.name, clubs.name
EMAIL_MAX = 254       # users.email
TITLE_MAX = 150       # events.title
LOCATION_MAX = 100    # events.location
PASSWORD_MIN = 8
PASSWORD_MAX = 128
CAPACITY_MAX = 100000

ROLES = [("student", "Student"), ("officer", "Officer"), ("admin", "Admin")]
MEMBERSHIP_STATUSES = [
    ("pending", "Pending"),
    ("active", "Active"),
    ("rejected", "Rejected"),
    ("withdrawn", "Withdrawn"),
]
CLUB_STATUSES = [("active", "Active"), ("inactive", "Inactive")]

SESSION_KEY = "ui_user_id"

ROLE_HOME = {
    "student": "ui:clubs",
    "officer": "ui:manage_clubs",
    "admin": "ui:manage_users",
}


def label_of(choices, value):
    return dict(choices).get(value, value)
