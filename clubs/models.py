"""Models mapped to the eight existing PostgreSQL tables.

managed=False tells Django not to create or alter these tables.
DO_NOTHING leaves deletion restrictions to PostgreSQL.
"""
from django.db import models
from django.utils import timezone

ROLES = [("student", "Student"), ("officer", "Club Officer"), ("admin", "Administrator")]
CLUB_STATUS = [("active", "Active"), ("inactive", "Inactive")]
MEMBER_ROLES = [("member", "Member"), ("officer", "Officer")]
MEMBER_STATUS = [(s, s.title()) for s in ("pending", "approved", "rejected", "withdrawn")]
REG_STATUS = [(s, s.title()) for s in ("confirmed", "cancelled")]


class User(models.Model):
    user_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(max_length=254, unique=True)
    password_hash = models.CharField(max_length=128)
    role = models.CharField(max_length=20, choices=ROLES)

    class Meta:
        managed = False
        db_table = "users"
        ordering = ["name", "user_id"]

    def __str__(self):
        return f"{self.name} ({self.email})"


class Category(models.Model):
    category_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Club(models.Model):
    club_id = models.AutoField(primary_key=True)
    category = models.ForeignKey(Category, db_column="category_id", on_delete=models.DO_NOTHING)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=CLUB_STATUS, default="active")

    class Meta:
        managed = False
        db_table = "clubs"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Membership(models.Model):
    membership_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, db_column="user_id", on_delete=models.DO_NOTHING)
    club = models.ForeignKey(Club, db_column="club_id", on_delete=models.DO_NOTHING)
    membership_role = models.CharField(max_length=20, choices=MEMBER_ROLES, default="member")
    status = models.CharField(max_length=20, choices=MEMBER_STATUS, default="pending")
    joined_at = models.DateTimeField(default=timezone.now, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "memberships"
        unique_together = [("user", "club")]
        ordering = ["-membership_id"]

    def __str__(self):
        return f"{self.user.name} — {self.club.name}"


class Event(models.Model):
    event_id = models.AutoField(primary_key=True)
    club = models.ForeignKey(Club, db_column="club_id", on_delete=models.DO_NOTHING)
    title = models.CharField(max_length=150)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    capacity = models.IntegerField()
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        managed = False
        db_table = "events"
        ordering = ["start_at", "event_id"]

    def __str__(self):
        return self.title


class EventRegistration(models.Model):
    registration_id = models.AutoField(primary_key=True)
    event = models.ForeignKey(Event, db_column="event_id", on_delete=models.DO_NOTHING)
    user = models.ForeignKey(User, db_column="user_id", on_delete=models.DO_NOTHING)
    status = models.CharField(max_length=20, choices=REG_STATUS, default="confirmed")
    registered_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = "event_registrations"
        unique_together = [("user", "event")]


class Announcement(models.Model):
    announcement_id = models.AutoField(primary_key=True)
    club = models.ForeignKey(Club, db_column="club_id", on_delete=models.DO_NOTHING)
    author = models.ForeignKey(User, db_column="author_id", on_delete=models.DO_NOTHING)
    title = models.CharField(max_length=150)
    content = models.TextField()
    published_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = "announcements"


class Attendance(models.Model):
    attendance_id = models.AutoField(primary_key=True)
    registration = models.OneToOneField(EventRegistration, db_column="registration_id", on_delete=models.DO_NOTHING)
    attended_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = "attendance"
