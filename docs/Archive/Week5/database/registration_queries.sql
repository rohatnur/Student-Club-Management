-- 1. Event capacity and registration counts
SELECT e.event_id, e.title, e.capacity,
    COUNT(*) FILTER (WHERE r.status = 'confirmed') AS confirmed,
    COUNT(*) FILTER (WHERE r.status = 'cancelled') AS cancelled,
    COUNT(a.attendance_id) AS attended,
    e.capacity - COUNT(*) FILTER (WHERE r.status = 'confirmed') AS places_left
FROM events e
LEFT JOIN event_registrations r ON e.event_id = r.event_id
LEFT JOIN attendance a ON r.registration_id = a.registration_id
GROUP BY e.event_id, e.title, e.capacity
ORDER BY e.event_id;

-- 2. Registrations for event 17
SELECT r.registration_id, u.name, r.status, r.registered_at
FROM event_registrations r
JOIN users u ON r.user_id = u.user_id
WHERE r.event_id = 17
ORDER BY r.registration_id;

-- 3. Registrations of student 21
SELECT r.registration_id, e.title, e.start_at, r.status
FROM event_registrations r
JOIN events e ON r.event_id = e.event_id
WHERE r.user_id = 21
ORDER BY e.start_at;

-- 4. Announcements for club 1
SELECT a.announcement_id, a.title, a.content, u.name AS author, a.published_at
FROM announcements a
JOIN users u ON a.author_id = u.user_id
WHERE a.club_id = 1
ORDER BY a.published_at DESC, a.announcement_id DESC;
