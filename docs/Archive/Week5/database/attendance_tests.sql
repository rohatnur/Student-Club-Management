-- 1. Cancelled registrations must not have attendance.
SELECT a.attendance_id
FROM attendance a
JOIN event_registrations r ON a.registration_id = r.registration_id
WHERE r.status = 'cancelled';

-- 2. Attendance must be within a completed event.
SELECT a.attendance_id
FROM attendance a
JOIN event_registrations r ON a.registration_id = r.registration_id
JOIN events e ON r.event_id = e.event_id
WHERE a.attended_at NOT BETWEEN e.start_at AND e.end_at
   OR e.end_at > CURRENT_TIMESTAMP;

-- 3. Attendance CRUD (registration 39 has no attendance in the seed).
BEGIN;
SELECT registration_id, attended_at FROM attendance WHERE registration_id = 39;

INSERT INTO attendance (registration_id, attended_at)
SELECT 39, start_at FROM events WHERE event_id = 1;
SELECT registration_id, attended_at FROM attendance WHERE registration_id = 39;

UPDATE attendance
SET attended_at = (SELECT end_at FROM events WHERE event_id = 1)
WHERE registration_id = 39;
SELECT registration_id, attended_at FROM attendance WHERE registration_id = 39;

DELETE FROM attendance WHERE registration_id = 39;
SELECT registration_id, attended_at FROM attendance WHERE registration_id = 39;
ROLLBACK;

-- 4. Duplicate attendance (expect UNIQUE error).
BEGIN;
INSERT INTO attendance (registration_id) VALUES (1);
ROLLBACK;

-- 5. Invalid registration (expect FOREIGN KEY error).
BEGIN;
INSERT INTO attendance (registration_id) VALUES (-1);
ROLLBACK;

-- 6. A registration with attendance cannot be deleted (expect RESTRICT error).
BEGIN;
DELETE FROM event_registrations WHERE registration_id = 1;
ROLLBACK;

-- 7. Check row counts after the tests.
SELECT COUNT(*) FROM attendance;
SELECT COUNT(*) FROM event_registrations;
