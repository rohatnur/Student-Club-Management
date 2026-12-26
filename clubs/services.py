"""Shared validation and persistence helpers from the Sprint 1 backend."""
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from .models import User, Category, Club, Membership, Event, EventRegistration, Attendance

DUMMY_HASH = make_password("unused-dummy-login-password")
MODELS = {"users": User, "categories": Category, "clubs": Club, "memberships": Membership, "events": Event}

def check_legacy_email(email, pk=None):


    matching = User.objects.filter(email__iexact=email).exclude(email=email)
    if pk is not None:
        matching = matching.exclude(pk=pk)
    if matching.exists():
        raise ValidationError("This email is already in use.")


def save_form(entity, user, obj, data):
    """Called inside transaction.atomic(); DB constraints are the final checks."""
    data = dict(data)
    if entity == "users":
        check_legacy_email(data["email"], obj.pk if obj else None)
        password = data.pop("password")
        if obj:
            if obj.pk == user.pk and data["role"] != obj.role:
                raise ValidationError("You cannot change your own role here.")
            if data["role"] != "officer" and Membership.objects.filter(
                user_id=obj.pk, membership_role="officer"
            ).exists():
                raise ValidationError("Remove this user's officer assignments before changing the role.")
            if password:
                data["password_hash"] = make_password(password)
        else:
            data["password_hash"] = make_password(password)
    elif entity == "memberships":
        target = User.objects.select_for_update().get(pk=data["user"].pk)
        if data["membership_role"] == "officer" and target.role != "officer":
            raise ValidationError("An officer assignment needs an officer account.")
    elif entity == "events" and obj:
        confirmed_count = EventRegistration.objects.filter(event_id=obj.pk, status="confirmed").count()
        if data["capacity"] >= 0 and data["capacity"] < confirmed_count:
            raise ValidationError("Capacity cannot be lower than the confirmed registration count.")
        if data["start_at"] != obj.start_at or data["end_at"] != obj.end_at:
            # The caller holds the event lock, as do all attendance writers.
            attendance = Attendance.objects.filter(registration__event_id=obj.pk)
            if attendance.exists() and (
                data["end_at"] > timezone.now()
                or attendance.filter(attended_at__lt=data["start_at"]).exists()
                or attendance.filter(attended_at__gt=data["end_at"]).exists()
            ):
                raise ValidationError("Event dates cannot exclude existing attendance or move it to the future.")
    if obj:
        for field, value in data.items():
            setattr(obj, field, value)
        obj.save(update_fields=list(data))
    else:
        MODELS[entity].objects.create(**data)



# Sprint 2: every registration write locks the same event row first.
@transaction.atomic
def change_registration(event_id, user_id, status, *, club_id=None, record_id=None,
                        create_only=False, student_action=False):
    events = Event.objects.all()
    if club_id is not None:
        events = events.filter(club_id=club_id)
    event = get_object_or_404(events.select_for_update(), pk=event_id)
    target = get_object_or_404(User, pk=user_id)
    records = EventRegistration.objects.filter(event=event, user=target)
    record = (get_object_or_404(records, pk=record_id) if record_id is not None
              else records.first())

    if create_only and record:
        raise ValidationError("A registration already exists. Update the existing record.")
    if status not in ("confirmed", "cancelled", "delete"):
        raise ValidationError("Invalid registration status.")
    if record and Attendance.objects.filter(registration=record).exists():
        raise ValidationError("A registration with attendance cannot be changed or deleted.")

    if status == "confirmed":
        if target.role != "student":
            raise ValidationError("Only students can register for events.")
        if record and record.status == "confirmed":
            raise ValidationError("Already registered.")
        if event.start_at <= timezone.now() or event.club.status != "active":
            raise ValidationError("Registration is closed for this event.")
        if EventRegistration.objects.filter(event=event, status="confirmed").count() >= event.capacity:
            raise ValidationError("This event is full.")
        if record:
            record.status = "confirmed"
            record.registered_at = timezone.now()
            record.save(update_fields=["status", "registered_at"])
        else:
            record = EventRegistration.objects.create(event=event, user=target)
    elif status == "cancelled":
        if not record or record.status != "confirmed":
            raise ValidationError("No confirmed registration to cancel.")
        if student_action and event.start_at <= timezone.now():
            raise ValidationError("Cancellation is closed because the event has started.")
        record.status = "cancelled"
        record.save(update_fields=["status"])
    else:
        if not record:
            raise ValidationError("Registration not found.")
        record.delete()
    return record


# Week 4: attendance operations share the Week 3 event lock.
@transaction.atomic
def save_attendance(club_id, event_id, registration_id, attended_at, *, editing=False):
    event = get_object_or_404(Event.objects.select_for_update(), pk=event_id, club_id=club_id)
    registration = get_object_or_404(EventRegistration, pk=registration_id, event=event)
    if registration.status != "confirmed":
        raise ValidationError("Only confirmed registrations can have attendance.")
    if event.end_at > timezone.now():
        raise ValidationError("Attendance can only be recorded after the event ends.")
    if not event.start_at <= attended_at <= event.end_at:
        raise ValidationError("Attendance time must be within the event.")
    record = Attendance.objects.filter(registration=registration).first()
    if editing:
        if record is None:
            raise ValidationError("No attendance record to edit.")
        record.attended_at = attended_at
        record.save(update_fields=["attended_at"])
    else:
        if record is not None:
            raise ValidationError("Attendance is already recorded. Use Edit.")
        record = Attendance.objects.create(registration=registration, attended_at=attended_at)
    return record


@transaction.atomic
def remove_attendance(club_id, event_id, registration_id):
    event = get_object_or_404(Event.objects.select_for_update(), pk=event_id, club_id=club_id)
    registration = get_object_or_404(EventRegistration, pk=registration_id, event=event)
    record = Attendance.objects.filter(registration=registration).first()
    if record is None:
        raise ValidationError("No attendance record to remove.")
    # Removal also permits correction of an invalid historic attendance row.
    record.delete()
