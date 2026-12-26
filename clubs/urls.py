"""Every URL name the templates use. The real backend should keep these names."""
from django.urls import path

from . import screens as v

C = "manage/clubs/<int:club_id>/"

urlpatterns = [
    path("", v.home, name="home"),
    path("login/", v.login, name="login"),
    path("logout/", v.logout, name="logout"),
    path("profile/", v.profile, name="profile"),
    path("profile/password/", v.password_change, name="password_change"),

    path("clubs/", v.club_list, name="club_list"),
    path("clubs/<int:club_id>/", v.club_detail, name="club_detail"),
    path("clubs/<int:club_id>/apply/", v.membership_apply, name="membership_apply"),
    path("memberships/", v.my_memberships, name="my_memberships"),
    path("memberships/<int:membership_id>/withdraw/", v.membership_withdraw, name="membership_withdraw"),
    path("events/", v.event_list, name="event_list"),
    path("events/<int:event_id>/", v.event_detail, name="event_detail"),

    path("manage/clubs/", v.my_clubs, name="my_clubs"),
    path("manage/events/", v.manage_event_index, name="manage_event_index"),
    path(C, v.manage_club_edit, name="manage_club_edit"),
    path(C + "members/", v.manage_members, name="manage_members"),
    path(C + "members/<int:membership_id>/decide/", v.manage_membership_decide, name="manage_membership_decide"),
    path(C + "events/", v.manage_events, name="manage_events"),
    path(C + "events/new/", v.manage_event_form, name="manage_event_create"),
    path(C + "events/<int:event_id>/edit/", v.manage_event_form, name="manage_event_edit"),
    path(C + "events/<int:event_id>/delete/", v.manage_event_delete, name="manage_event_delete"),

    path("admin/users/", v.user_list, name="user_list"),
    path("admin/users/new/", v.user_form, name="user_create"),
    path("admin/users/<int:user_id>/edit/", v.user_form, name="user_edit"),
    path("admin/users/<int:user_id>/delete/", v.user_delete, name="user_delete"),
    path("admin/categories/", v.category_list, name="category_list"),
    path("admin/categories/new/", v.category_save, name="category_create"),
    path("admin/categories/<int:category_id>/update/", v.category_save, name="category_update"),
    path("admin/categories/<int:category_id>/delete/", v.category_delete, name="category_delete"),
    path("admin/clubs/", v.admin_club_list, name="admin_club_list"),
    path("admin/clubs/new/", v.admin_club_form, name="admin_club_create"),
    path("admin/clubs/<int:club_id>/edit/", v.admin_club_form, name="admin_club_edit"),
    path("admin/clubs/<int:club_id>/delete/", v.admin_club_delete, name="admin_club_delete"),
    path("admin/memberships/", v.membership_list, name="membership_list"),
    path("admin/memberships/new/", v.membership_save, name="membership_create"),
    path("admin/memberships/<int:membership_id>/update/", v.membership_save, name="membership_update"),
    path("admin/memberships/<int:membership_id>/delete/", v.membership_delete, name="membership_delete"),

    # Week 3
    path("registrations/", v.my_registrations, name="my_registrations"),
    path("events/<int:event_id>/register/", v.event_register, name="event_register"),
    path("registrations/<int:registration_id>/cancel/", v.registration_cancel, name="registration_cancel"),
    path(C + "events/<int:event_id>/registrations/", v.manage_registrations, name="manage_registrations"),
    path(C + "events/<int:event_id>/registrations/new/", v.manage_registration_create, name="manage_registration_create"),
    path(C + "events/<int:event_id>/registrations/<int:registration_id>/update/", v.manage_registration_update, name="manage_registration_update"),
    path(C + "events/<int:event_id>/registrations/<int:registration_id>/delete/", v.manage_registration_delete, name="manage_registration_delete"),
    path(C + "announcements/", v.manage_announcements, name="manage_announcements"),
    path(C + "announcements/new/", v.manage_announcement_form, name="manage_announcement_create"),
    path(C + "announcements/<int:announcement_id>/edit/", v.manage_announcement_form, name="manage_announcement_edit"),
    path(C + "announcements/<int:announcement_id>/delete/", v.manage_announcement_delete, name="manage_announcement_delete"),
    # Week 4
    path("attendance/", v.my_attendance, name="my_attendance"),
    path(C + "events/<int:event_id>/attendance/", v.manage_attendance, name="manage_attendance"),
    path(C + "events/<int:event_id>/attendance/<int:registration_id>/new/", v.manage_attendance_create, name="manage_attendance_create"),
    path(C + "events/<int:event_id>/attendance/<int:registration_id>/edit/", v.manage_attendance_update, name="manage_attendance_update"),
    path(C + "events/<int:event_id>/attendance/<int:registration_id>/delete/", v.manage_attendance_delete, name="manage_attendance_delete"),
    path("reports/", v.reports, name="reports"),
]
