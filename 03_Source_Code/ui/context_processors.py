from django.urls import reverse

# Role menus (FE-01). Screens that arrive in later weeks already have a safe
# placeholder page behind the same URL, so no menu item is ever a broken link.
MENUS = {
    "student": [
        ("Clubs", "ui:clubs"),
        ("My memberships", "ui:my_memberships"),
        ("Events", "ui:events"),
        ("My registrations", "ui:my_registrations"),
        ("Announcements", "ui:announcements"),
        ("My attendance", "ui:my_attendance"),
        ("Profile", "ui:profile"),
    ],
    "officer": [
        ("My clubs", "ui:manage_clubs"),
        ("Events", "ui:manage_events"),
        ("Announcements", "ui:announcements"),
        ("Reports", "ui:reports"),
        ("Profile", "ui:profile"),
    ],
    "admin": [
        ("Users", "ui:manage_users"),
        ("Categories", "ui:manage_categories"),
        ("Clubs", "ui:manage_clubs"),
        ("Memberships", "ui:manage_memberships"),
        ("Events", "ui:manage_events"),
        ("Announcements", "ui:announcements"),
        ("Reports", "ui:reports"),
        ("Profile", "ui:profile"),
    ],
}


def ui_menu(request):
    user = getattr(request, "ui_user", None)
    if not user:
        return {"ui_user": None, "ui_menu": []}
    items = []
    for label, url_name in MENUS.get(user["role"], []):
        url = reverse(url_name)
        items.append({"label": label, "url": url, "active": request.path.startswith(url)})
    return {"ui_user": user, "ui_menu": items}
