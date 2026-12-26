-- R01. Approved members per club
SELECT c.club_id, c.name AS club, ca.name AS category,
       COUNT(m.membership_id) AS approved_members
FROM clubs c
JOIN categories ca ON c.category_id = ca.category_id
LEFT JOIN memberships m ON c.club_id = m.club_id
    AND m.status = 'approved'
-- WHERE c.category_id = 1
GROUP BY c.club_id, c.name, ca.name
ORDER BY c.club_id;

-- R02. Places left at upcoming events
SELECT e.event_id, c.name AS club, e.title,
       e.capacity - COUNT(r.registration_id) AS places_left
FROM events e
JOIN clubs c ON e.club_id = c.club_id
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
WHERE e.start_at > CURRENT_TIMESTAMP
GROUP BY e.event_id, c.name, e.title, e.capacity
ORDER BY e.event_id;

-- R03. Student attendance (example dates)
SELECT u.user_id, u.name, COUNT(a.attendance_id) AS attended
FROM users u
JOIN event_registrations r ON u.user_id = r.user_id
JOIN events e ON r.event_id = e.event_id
LEFT JOIN attendance a ON r.registration_id = a.registration_id
WHERE u.role = 'student' AND r.status = 'confirmed'
    AND e.start_at >= '2026-09-01'
    AND e.start_at < '2027-02-01'
GROUP BY u.user_id, u.name
ORDER BY u.user_id;

-- R04. Events per club in a selected period
-- Example dates for testing; replace both with semester dates.
SELECT c.club_id, c.name AS club, COUNT(e.event_id) AS total_events
FROM clubs c
LEFT JOIN events e ON c.club_id = e.club_id
    AND e.start_at >= '2026-09-01'
    AND e.start_at < '2027-02-01'
GROUP BY c.club_id, c.name
ORDER BY total_events DESC, c.club_id;

-- R05. Attendance percentage per event
SELECT e.event_id, e.title,
       100.0 * COUNT(a.attendance_id) /
       NULLIF(COUNT(r.registration_id), 0) AS attendance_rate
FROM events e
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
LEFT JOIN attendance a ON r.registration_id = a.registration_id
GROUP BY e.event_id, e.title
ORDER BY e.event_id;
