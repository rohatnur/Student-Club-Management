"""Shared validation and persistence helpers from the Sprint 1 backend."""
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from .models import User, Category, Club, Membership, Event, EventRegistration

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
    if obj:
        for field, value in data.items():
            setattr(obj, field, value)
        obj.save(update_fields=list(data))
    else:
        MODELS[entity].objects.create(**data)

