-- 1. Check number of records

SELECT COUNT(*) FROM users;
SELECT COUNT(*) FROM categories;
SELECT COUNT(*) FROM clubs;
SELECT COUNT(*) FROM memberships;
SELECT COUNT(*) FROM events;
SELECT COUNT(*) FROM event_registrations;
SELECT COUNT(*) FROM announcements;
SELECT COUNT(*) FROM attendance;


-- 2. Check event capacity

SELECT event_id, title, capacity
FROM events;

SELECT event_id, COUNT(*) AS confirmed
FROM event_registrations
WHERE status = 'confirmed'
GROUP BY event_id;


-- 3. Check attendance

SELECT a.attendance_id
FROM attendance a
JOIN event_registrations r
ON a.registration_id = r.registration_id
WHERE r.status <> 'confirmed';

SELECT a.attendance_id
FROM attendance a
JOIN event_registrations r
ON a.registration_id = r.registration_id
JOIN events e
ON r.event_id = e.event_id
WHERE a.attended_at < e.start_at
   OR a.attended_at > e.end_at
   OR e.end_at > CURRENT_TIMESTAMP;


-- 4. Check officer roles

SELECT m.membership_id
FROM memberships m
JOIN users u ON m.user_id = u.user_id
WHERE m.membership_role = 'officer'
AND u.role <> 'officer';


-- 5. Duplicate email test

BEGIN;

INSERT INTO users (name, email, password_hash, role)
VALUES ('Test User', 'admin@example.com', 'test', 'student');

ROLLBACK;


-- 6. Duplicate membership test

BEGIN;

INSERT INTO memberships (user_id, club_id)
VALUES (2, 1);

ROLLBACK;


-- 7. Duplicate registration test

BEGIN;

INSERT INTO event_registrations (event_id, user_id)
VALUES (1, 8);

ROLLBACK;


-- 8. Duplicate attendance test

BEGIN;

INSERT INTO attendance (registration_id)
VALUES (1);

ROLLBACK;


-- 9. Invalid membership status test

BEGIN;

UPDATE memberships
SET status = 'wrong'
WHERE membership_id = 1;

ROLLBACK;


-- 10. Invalid capacity test

BEGIN;

UPDATE events
SET capacity = 0
WHERE event_id = 1;

ROLLBACK;


-- 11. Invalid event date test

BEGIN;

UPDATE events
SET end_at = start_at
WHERE event_id = 1;

ROLLBACK;


-- 12. Foreign key test

BEGIN;

INSERT INTO clubs (category_id, name)
VALUES (-1, 'Test Club');

ROLLBACK;


-- 13. Delete restriction test

BEGIN;

DELETE FROM categories
WHERE category_id = 1;

ROLLBACK;


-- 14. Invalid user role test

BEGIN;

UPDATE users
SET role = 'wrong'
WHERE user_id = 1;

ROLLBACK;


-- 15. Invalid club status test

BEGIN;

UPDATE clubs
SET status = 'wrong'
WHERE club_id = 1;

ROLLBACK;


-- 16. Invalid registration status test

BEGIN;

UPDATE event_registrations
SET status = 'wrong'
WHERE registration_id = 1;

ROLLBACK;


-- 17. CRUD test

BEGIN;

INSERT INTO categories (name)
VALUES ('Test Category');

SELECT * FROM categories
WHERE name = 'Test Category';

UPDATE categories
SET name = 'New Category'
WHERE name = 'Test Category';

SELECT * FROM categories
WHERE name = 'New Category';

DELETE FROM categories
WHERE name = 'New Category';

SELECT * FROM categories
WHERE name = 'New Category';

ROLLBACK;

-- 18. Cancellation and capacity check

BEGIN;

-- Before cancellation
SELECT e.event_id,
       e.capacity,
       COUNT(r.registration_id) FILTER
           (WHERE r.status = 'confirmed') AS confirmed,
       COUNT(r.registration_id) FILTER
           (WHERE r.status = 'cancelled') AS cancelled,
       e.capacity - COUNT(r.registration_id) FILTER
           (WHERE r.status = 'confirmed') AS places_left
FROM events e
LEFT JOIN event_registrations r
ON e.event_id = r.event_id
WHERE e.event_id = 16
GROUP BY e.event_id, e.capacity;

-- Cancel one registration
UPDATE event_registrations
SET status = 'cancelled'
WHERE event_id = 16
AND user_id = 18;

-- After cancellation
SELECT e.event_id,
       e.capacity,
       COUNT(r.registration_id) FILTER
           (WHERE r.status = 'confirmed') AS confirmed,
       COUNT(r.registration_id) FILTER
           (WHERE r.status = 'cancelled') AS cancelled,
       e.capacity - COUNT(r.registration_id) FILTER
           (WHERE r.status = 'confirmed') AS places_left
FROM events e
LEFT JOIN event_registrations r
ON e.event_id = r.event_id
WHERE e.event_id = 16
GROUP BY e.event_id, e.capacity;

ROLLBACK;