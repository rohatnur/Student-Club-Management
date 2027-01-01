from unicodedata import normalize

from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import (Category, Club, User, ROLES, CLUB_STATUS,
                     MEMBER_ROLES, MEMBER_STATUS)


class LoginForm(forms.Form):
    email = forms.EmailField(max_length=254)
    password = forms.CharField(max_length=128, strip=False, widget=forms.PasswordInput)


class ProfileForm(forms.Form):
    name = forms.CharField(max_length=100)
    email = forms.EmailField(max_length=254)
    password = forms.CharField(label="New password (optional)", max_length=128,
                               strip=False, required=False, widget=forms.PasswordInput)

    def clean_name(self):
        name = normalize("NFC", self.cleaned_data["name"])
        # Project rule: full names contain only letters and spaces.
        if not all(char.isalpha() or char == " " for char in name):
            raise forms.ValidationError("Full name must contain only letters and spaces.")
        return name

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean_password(self):
        password = self.cleaned_data["password"]
        if password:
            validate_password(password, User(name=self.cleaned_data.get("name", ""),
                                            email=self.cleaned_data.get("email", "")))
        return password


class UserForm(ProfileForm):
    role = forms.ChoiceField(choices=ROLES)

    def __init__(self, *args, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not editing:
            self.fields["password"].required = True
            self.fields["password"].label = "Password"


class CategoryForm(forms.Form):
    name = forms.CharField(max_length=100)


class OfficerClubForm(forms.Form):
    name = forms.CharField(max_length=100)
    description = forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), required=False)


class ClubForm(OfficerClubForm):
    category = forms.ModelChoiceField(queryset=Category.objects.all())
    status = forms.ChoiceField(choices=CLUB_STATUS)


class MembershipForm(forms.Form):
    user = forms.ModelChoiceField(queryset=User.objects.all())
    club = forms.ModelChoiceField(queryset=Club.objects.all())
    membership_role = forms.ChoiceField(choices=MEMBER_ROLES)
    status = forms.ChoiceField(choices=MEMBER_STATUS)

    def __init__(self, *args, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        if editing:
            self.fields["user"].disabled = True
            self.fields["club"].disabled = True

    def clean(self):
        data = super().clean()
        user = data.get("user")
        if data.get("membership_role") == "officer":
            if user and user.role != "officer":
                self.add_error("membership_role", "Select a user with the Club Officer role first.")
            if data.get("status") != "approved":
                self.add_error("status", "An officer assignment must be approved.")
        return data


class EventSearchForm(forms.Form):
    tag = forms.CharField(max_length=30, required=False)
    location = forms.CharField(max_length=150, required=False)

    def clean_tag(self):
        return " ".join(self.cleaned_data["tag"].split()).lower()


class EventForm(forms.Form):
    club = forms.ModelChoiceField(queryset=Club.objects.all())
    title = forms.CharField(max_length=150)
    start_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}))
    end_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}))

    capacity = forms.IntegerField(max_value=2147483647, min_value=-2147483648)
    location = forms.CharField(max_length=150, required=False)
    tags = forms.CharField(max_length=200, required=False)
    requirements = forms.CharField(max_length=300, required=False)

    def clean_tags(self):
        tags = []
        for value in self.cleaned_data["tags"].split(","):
            tag = " ".join(value.split()).lower()
            if tag and tag not in tags:
                tags.append(tag)
        if len(tags) > 5 or any(len(tag) > 30 for tag in tags):
            raise forms.ValidationError("Use at most 5 tags of up to 30 characters each.")
        return tags

    def clean(self):
        data = super().clean()
        keys = ("location", "tags", "requirements")
        # Older forms without these inputs must not erase event details.
        if any(key in self.data for key in keys):
            data["details"] = {key: data.get(key) for key in keys if key in self.data}
        for key in keys:
            data.pop(key, None)
        return data

    def __init__(self, *args, club_queryset=None, **kwargs):
        super().__init__(*args, **kwargs)
        if club_queryset is not None:
            self.fields["club"].queryset = club_queryset


class RegistrationCreateForm(forms.Form):
    user_id = forms.ModelChoiceField(queryset=User.objects.filter(role="student"))


class RegistrationStatusForm(forms.Form):
    status = forms.ChoiceField(choices=[("confirmed", "Confirmed"), ("cancelled", "Cancelled")])


class AnnouncementForm(forms.Form):
    title = forms.CharField(max_length=150)
    content = forms.CharField(widget=forms.Textarea(attrs={"rows": 5}))


class AttendanceForm(forms.Form):
    attended_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
        label="Attendance time",
    )


class ReportFilterForm(forms.Form):
    category_id = forms.ModelChoiceField(queryset=Category.objects.all(), required=False, label="Category (R01)")
    start_date = forms.DateField(widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    end_date = forms.DateField(widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and start > end:
            self.add_error("end_date", "End date must not be earlier than start date.")
        if end and end.year >= 9999:
            self.add_error("end_date", "Choose an earlier end date.")
        return data
