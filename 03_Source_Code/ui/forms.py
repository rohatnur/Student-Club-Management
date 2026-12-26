"""
Forms (FE-04). Limits come from constants.py (mirror of the SQL schema).

Django renders HTML5 attributes (maxlength, minlength, min, required, type) and
static/ui/js/ui.js turns them into readable inline messages. The same rules run
again on the server, and the data layer repeats the database rules, so client
validation never replaces server checks.
"""
from django import forms

from . import constants as C

INVALID_CHOICE = "Select a valid option from the list."


def fk_field(label, items, required=True, empty_label="Select..."):
    """Select box for a foreign key. `items` is [(id, text), ...]; value is returned as int or None."""
    return forms.TypedChoiceField(
        label=label,
        required=required,
        choices=[("", empty_label)] + [(i, text) for i, text in items],
        coerce=int,
        empty_value=None,
        error_messages={"required": f"Select a {label.lower()}.", "invalid_choice": INVALID_CHOICE},
    )


def enum_field(label, choices):
    return forms.ChoiceField(
        label=label,
        choices=[("", "Select...")] + list(choices),
        error_messages={"required": f"Select a {label.lower()}.", "invalid_choice": INVALID_CHOICE},
    )


class LoginForm(forms.Form):
    email = forms.EmailField(
        max_length=C.EMAIL_MAX,
        widget=forms.EmailInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        strip=False,
        max_length=C.PASSWORD_MAX,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class UserForm(forms.Form):
    full_name = forms.CharField(label="Full name", max_length=C.NAME_MAX)
    email = forms.EmailField(label="Email", max_length=C.EMAIL_MAX)
    role = enum_field("Role", C.ROLES)
    password = forms.CharField(
        label="Password",
        min_length=C.PASSWORD_MIN,
        max_length=C.PASSWORD_MAX,
        strip=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        help_text=f"At least {C.PASSWORD_MIN} characters.",
    )

    def __init__(self, *args, is_edit=False, **kwargs):
        super().__init__(*args, **kwargs)
        if is_edit:
            self.fields["password"].required = False
            self.fields["password"].label = "New password"
            self.fields["password"].help_text = (
                f"Leave blank to keep the current password. Otherwise at least {C.PASSWORD_MIN} characters."
            )


class CategoryForm(forms.Form):
    name = forms.CharField(label="Name", max_length=C.NAME_MAX)


class ClubForm(forms.Form):
    """Admin: full club record (A03)."""
    name = forms.CharField(label="Name", max_length=C.NAME_MAX)
    description = forms.CharField(label="Description", required=False, widget=forms.Textarea(attrs={"rows": 4}))
    status = enum_field("Status", C.CLUB_STATUSES)

    def __init__(self, *args, categories=(), officers=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category_id"] = fk_field("Category", categories, empty_label="Select a category")
        self.fields["officer_id"] = fk_field("Officer", officers, required=False, empty_label="No officer assigned")
        self.order_fields(["name", "description", "category_id", "status", "officer_id"])


class ClubInfoForm(forms.Form):
    """Officer: edit own club's name and description (O01)."""
    name = forms.CharField(label="Name", max_length=C.NAME_MAX)
    description = forms.CharField(label="Description", required=False, widget=forms.Textarea(attrs={"rows": 5}))


class MembershipForm(forms.Form):
    status = enum_field("Status", C.MEMBERSHIP_STATUSES)

    def __init__(self, *args, students=(), clubs=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["user_id"] = fk_field("Student", students, empty_label="Select a student")
        self.fields["club_id"] = fk_field("Club", clubs, empty_label="Select a club")
        self.order_fields(["user_id", "club_id", "status"])


class AssignOfficerForm(forms.Form):
    def __init__(self, *args, clubs=(), officers=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["club_id"] = fk_field("Club", clubs, empty_label="Select a club")
        self.fields["officer_id"] = fk_field("Officer", officers, required=False, empty_label="No officer")


class EventForm(forms.Form):
    title = forms.CharField(label="Title", max_length=C.TITLE_MAX)
    description = forms.CharField(label="Description", required=False, widget=forms.Textarea(attrs={"rows": 4}))
    event_date = forms.DateField(
        label="Date",
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        input_formats=["%Y-%m-%d"],
        error_messages={"required": "Enter the event date.", "invalid": "Enter a valid date (YYYY-MM-DD)."},
    )
    location = forms.CharField(label="Location", max_length=C.LOCATION_MAX, required=False)
    capacity = forms.IntegerField(
        label="Capacity",
        min_value=1,
        max_value=C.CAPACITY_MAX,
        error_messages={
            "required": "Enter the capacity.",
            "invalid": "Capacity must be a whole number.",
            "min_value": "Capacity must be at least 1.",
            "max_value": f"Capacity can be at most {C.CAPACITY_MAX}.",
        },
    )

    def __init__(self, *args, clubs=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["club_id"] = fk_field("Club", clubs, empty_label="Select a club")
        self.order_fields(["club_id", "title", "description", "event_date", "location", "capacity"])
