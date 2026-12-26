from django.urls import path

from . import views as v

app_name = "ui"

urlpatterns = [
    path("", v.home, name="home"),
    # C01 / C03
    path("login/", v.login_view, name="login"),
    path("logout/", v.logout_view, name="logout"),
    # S01, S02
    path("clubs/", v.clubs_list, name="clubs"),
    path("clubs/<int:club_id>/", v.club_detail, name="club_detail"),
    path("clubs/<int:club_id>/apply/", v.club_apply, name="club_apply"),
    path("my/memberships/", v.my_memberships, name="my_memberships"),
    path("my/memberships/<int:membership_id>/withdraw/", v.membership_withdraw, name="membership_withdraw"),
    path("my/memberships/<int:membership_id>/reapply/", v.membership_reapply, name="membership_reapply"),
    # O01, O02 (admin also reaches the same detail page)
    path("manage/clubs/", v.manage_clubs, name="manage_clubs"),
    path("manage/clubs/<int:club_id>/", v.manage_club_detail, name="manage_club_detail"),
    path("manage/memberships/<int:membership_id>/decision/", v.membership_decide, name="membership_decide"),
    # A01 users
    path("manage/users/", v.entity_list, {"key": "users"}, name="manage_users"),
    path("manage/users/new/", v.entity_form, {"key": "users"}, name="manage_users_new"),
    path("manage/users/<int:obj_id>/edit/", v.entity_form, {"key": "users"}, name="manage_users_edit"),
    path("manage/users/<int:obj_id>/delete/", v.entity_delete, {"key": "users"}, name="manage_users_delete"),
    # A02 categories
    path("manage/categories/", v.entity_list, {"key": "categories"}, name="manage_categories"),
    path("manage/categories/new/", v.entity_form, {"key": "categories"}, name="manage_categories_new"),
    path("manage/categories/<int:obj_id>/edit/", v.entity_form, {"key": "categories"}, name="manage_categories_edit"),
    path("manage/categories/<int:obj_id>/delete/", v.entity_delete, {"key": "categories"}, name="manage_categories_delete"),
    # A03 clubs (admin)
    path("manage/clubs/new/", v.entity_form, {"key": "clubs"}, name="manage_clubs_new"),
    path("manage/clubs/<int:obj_id>/edit/", v.entity_form, {"key": "clubs"}, name="manage_clubs_edit"),
    path("manage/clubs/<int:obj_id>/delete/", v.entity_delete, {"key": "clubs"}, name="manage_clubs_delete"),
    # A04 memberships + officer assignment
    path("manage/memberships/", v.manage_memberships, name="manage_memberships"),
    path("manage/memberships/new/", v.entity_form, {"key": "memberships"}, name="manage_memberships_new"),
    path("manage/memberships/<int:obj_id>/edit/", v.entity_form, {"key": "memberships"}, name="manage_memberships_edit"),
    path("manage/memberships/<int:obj_id>/delete/", v.entity_delete, {"key": "memberships"}, name="manage_memberships_delete"),
    path("manage/assign-officer/", v.assign_officer, name="assign_officer"),
    # A05 / O03 basic event CRUD
    path("manage/events/", v.entity_list, {"key": "events"}, name="manage_events"),
    path("manage/events/new/", v.entity_form, {"key": "events"}, name="manage_events_new"),
    path("manage/events/<int:obj_id>/edit/", v.entity_form, {"key": "events"}, name="manage_events_edit"),
    path("manage/events/<int:obj_id>/delete/", v.entity_delete, {"key": "events"}, name="manage_events_delete"),
    # Placeholders for Week 3-4 screens (safe navigation, no broken links)
    path("profile/", v.placeholder, {"key": "profile"}, name="profile"),
    path("events/", v.placeholder, {"key": "events"}, name="events"),
    path("my/registrations/", v.placeholder, {"key": "my_registrations"}, name="my_registrations"),
    path("announcements/", v.placeholder, {"key": "announcements"}, name="announcements"),
    path("my/attendance/", v.placeholder, {"key": "my_attendance"}, name="my_attendance"),
    path("reports/", v.placeholder, {"key": "reports"}, name="reports"),
    path("manage/events/<int:event_id>/registrations/", v.placeholder, {"key": "event_registrations"}, name="event_registrations"),
    path("manage/events/<int:event_id>/attendance/", v.placeholder, {"key": "event_attendance"}, name="event_attendance"),
]
