-- Run ONLY on a fresh test DB, using two pgAdmin Query Tools.
-- Run one block/command at a time; do not run the whole file at once.
-- Seed event 17 has capacity 2 and one confirmed registration.
-- Users 6 and 7 have no registration for event 17.
SELECT e.event_id, e.capacity, COUNT(r.registration_id) AS confirmed
FROM events e
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
WHERE e.event_id = 17
GROUP BY e.event_id, e.capacity;

-- TEST 1. Forced error and rollback (one session).
-- Run the following commands separately:
-- BEGIN ISOLATION LEVEL READ COMMITTED;
-- SELECT register_event(17, 6); -- succeeds: takes the last place
-- SELECT register_event(17, 7); -- must fail: event is full (23514)
-- ROLLBACK;
-- Expected: zero rows for users 6 and 7; first write also rolled back.
SELECT * FROM event_registrations
WHERE event_id = 17 AND user_id IN (6, 7);

-- TEST 2. Two concurrent sessions (capture both consoles).
-- Session A:
-- BEGIN ISOLATION LEVEL READ COMMITTED;
-- SELECT register_event(17, 6);
-- Leave A open without committing.
--
-- Session B:
-- BEGIN ISOLATION LEVEL READ COMMITTED;
-- SELECT register_event(17, 7);
-- B should wait for A's event row lock.
--
-- Session A:
-- COMMIT;
--
-- Session B: expected full error (23514), then run:
-- ROLLBACK;
--
-- Verify in either session (only user 6 should be present):
SELECT * FROM event_registrations
WHERE event_id = 17 AND user_id IN (6, 7);

-- Capacity verification (expected zero overbooked events).
SELECT e.event_id, e.capacity, COUNT(r.registration_id) AS confirmed
FROM events e
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
GROUP BY e.event_id, e.capacity
HAVING COUNT(r.registration_id) > e.capacity;

-- Cleanup committed demo registration only, in the fresh test DB:
-- DELETE FROM event_registrations WHERE event_id = 17 AND user_id = 6;
-- Check original seed count (40).
SELECT COUNT(*) FROM event_registrations;

-- TEST 3. Negative database checks. Run each test separately, then ROLLBACK.
-- BEGIN;
-- INSERT INTO users(name, email, password_hash, role)
-- VALUES ('Duplicate Test', 'admin@example.com', 'test', 'student');
-- ROLLBACK; -- expected 23505 duplicate email
--
-- BEGIN;
-- UPDATE events SET capacity = 0 WHERE event_id = 20;
-- ROLLBACK; -- expected 23514 invalid capacity
--
-- BEGIN;
-- INSERT INTO clubs(category_id, name) VALUES (-1, 'Invalid Club');
-- ROLLBACK; -- expected 23503 missing foreign key
--
-- BEGIN;
-- UPDATE users SET name = NULL WHERE user_id = 1;
-- ROLLBACK; -- expected 23502 NOT NULL
--
-- BEGIN;
-- UPDATE events SET end_at = start_at WHERE event_id = 1;
-- ROLLBACK; -- expected 23514 invalid dates
--
-- BEGIN;
-- UPDATE events SET capacity = 1 WHERE event_id = 16;
-- ROLLBACK; -- expected 23514: capacity below confirmed registrations
--
-- BEGIN;
-- UPDATE events SET details = '[]'::jsonb WHERE event_id = 1;
-- ROLLBACK; -- expected 23514: details must be a JSON object
--
-- BEGIN;
-- UPDATE event_registrations SET status = 'cancelled' WHERE registration_id = 1;
-- ROLLBACK; -- expected 23514: attendance exists
--
-- UI tests must also be performed through the actual application.
