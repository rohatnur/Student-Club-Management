"""Translate actual PostgreSQL constraint errors into friendly messages."""


def database_message(error):
    cause = error.__cause__
    code = getattr(cause, "sqlstate", None)
    diag = getattr(cause, "diag", None)
    constraint = getattr(diag, "constraint_name", "")
    if code == "23505":
        return {
            "users_email_key": "This email is already in use.",
            "categories_name_key": "A category with this name already exists.",
            "clubs_name_key": "A club with this name already exists.",
            "event_registrations_user_id_event_id_key": "Already registered.",
            "memberships_user_id_club_id_key": "This user already has a membership for this club.",
        }.get(constraint, "This record already exists.")
    if code in ("23503", "23001"):
        return "This record cannot be changed or deleted because related records exist."
    if code == "23514":
        messages = {
            "events_capacity_floor": "Capacity cannot be lower than confirmed registrations.",
            "events_details_object": "Event details must be a JSON object.",
            "event_registrations_capacity": "This event is full.",
            "registration_attendance_guard": "A registration with attendance cannot be changed or deleted.",
        }
        if getattr(diag, "message_primary", "") == "Upcoming event not found.":
            return "Registration is closed for this event."
        if constraint in messages:
            return messages[constraint]
        if constraint == "events_capacity_check":
            return "Capacity must be greater than zero."
        if constraint == "events_check":
            return "End time must be after start time."
        return "The value does not meet the database rules. Check the form."
    if code == "23502":
        return "A required value is missing."
    return "The database rejected this change. Please check the input."
