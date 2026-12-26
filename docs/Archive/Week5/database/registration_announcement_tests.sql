-- 1. Check for events over capacity
SELECT e.event_id, e.capacity, COUNT(r.registration_id) AS confirmed
FROM events e
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
GROUP BY e.event_id, e.capacity
HAVING COUNT(r.registration_id) > e.capacity;

-- 2. Check empty places (0, 1, 20)
SELECT e.event_id, e.capacity - COUNT(r.registration_id) AS places_left
FROM events e
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
WHERE e.event_id IN (16, 17, 20)
GROUP BY e.event_id, e.capacity
ORDER BY e.event_id;

-- 3. Re-register and cancel (same row)
BEGIN;
SELECT * FROM event_registrations WHERE registration_id = 34;

UPDATE event_registrations SET status = 'confirmed' WHERE registration_id = 34;
SELECT * FROM event_registrations WHERE registration_id = 34;
SELECT COUNT(*) FROM event_registrations WHERE event_id = 17 AND status = 'confirmed';

UPDATE event_registrations SET status = 'cancelled' WHERE registration_id = 34;
SELECT * FROM event_registrations WHERE registration_id = 34;
SELECT COUNT(*) FROM event_registrations WHERE event_id = 17 AND status = 'confirmed';
ROLLBACK;

-- 4. Duplicate registration (expect UNIQUE error)
BEGIN;
INSERT INTO event_registrations (event_id, user_id) VALUES (17, 20);
ROLLBACK;

-- 5. Check attendance of cancelled registrations
SELECT a.attendance_id
FROM attendance a
JOIN event_registrations r ON a.registration_id = r.registration_id
WHERE r.status = 'cancelled';

-- 6. Find announcements by users without permission
SELECT a.announcement_id
FROM announcements a
JOIN users u ON a.author_id = u.user_id
LEFT JOIN memberships m ON a.author_id = m.user_id
    AND a.club_id = m.club_id
    AND u.role = 'officer'
    AND m.membership_role = 'officer'
    AND m.status = 'approved'
WHERE u.role <> 'admin' AND m.membership_id IS NULL;

-- 7. Announcement CRUD
BEGIN;
INSERT INTO announcements (club_id, author_id, title, content)
VALUES (1, 2, 'Test Announcement', 'Test content');
SELECT * FROM announcements WHERE title = 'Test Announcement';

UPDATE announcements SET content = 'New content' WHERE title = 'Test Announcement';
SELECT * FROM announcements WHERE title = 'Test Announcement';

DELETE FROM announcements WHERE title = 'Test Announcement';
SELECT * FROM announcements WHERE title = 'Test Announcement';
ROLLBACK;

-- 8. Invalid club (expect FOREIGN KEY error)
BEGIN;
INSERT INTO announcements (club_id, author_id, title, content)
VALUES (-1, 2, 'Test Announcement', 'Test content');
ROLLBACK;

-- 9. Invalid author (expect FOREIGN KEY error)
BEGIN;
INSERT INTO announcements (club_id, author_id, title, content)
VALUES (1, -1, 'Test Announcement', 'Test content');
ROLLBACK;
