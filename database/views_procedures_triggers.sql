BEGIN;

-- R01. Approved club members and category; rank within each category.
CREATE OR REPLACE VIEW report_club_members AS
WITH approved AS (
    SELECT club_id, COUNT(*) FILTER (WHERE status = 'approved') AS approved_members
    FROM memberships
    GROUP BY club_id
    HAVING COUNT(*) FILTER (WHERE status = 'approved') > 0
)
SELECT c.club_id, c.name AS club, ca.name AS category,
       COALESCE(a.approved_members, 0) AS approved_members,
       RANK() OVER (PARTITION BY c.category_id
                    ORDER BY COALESCE(a.approved_members, 0) DESC) AS category_rank,
       c.category_id
FROM clubs c
JOIN categories ca ON c.category_id = ca.category_id
LEFT JOIN approved a ON c.club_id = a.club_id;

-- R02. Remaining places in upcoming events.
CREATE OR REPLACE VIEW report_places_left AS
SELECT e.event_id, c.name AS club, e.title, e.start_at,
       e.capacity - COUNT(r.registration_id) AS places_left,
       e.club_id, e.capacity, COUNT(r.registration_id) AS confirmed
FROM events e
JOIN clubs c ON e.club_id = c.club_id
LEFT JOIN event_registrations r ON e.event_id = r.event_id
    AND r.status = 'confirmed'
WHERE e.start_at > CURRENT_TIMESTAMP AND c.status = 'active'
GROUP BY e.event_id, c.name, e.title, e.start_at, e.capacity;

-- R03. Attendance by student and date (allows any date range).
CREATE OR REPLACE VIEW report_student_attendance AS
SELECT u.user_id, u.name, e.start_at::date AS event_date,
       COUNT(a.attendance_id) AS attended, e.club_id
FROM users u
JOIN event_registrations r ON u.user_id = r.user_id
JOIN events e ON r.event_id = e.event_id
LEFT JOIN attendance a ON r.registration_id = a.registration_id
WHERE u.role = 'student' AND r.status = 'confirmed'
GROUP BY u.user_id, u.name, e.start_at::date, e.club_id;

-- R04. Club activity by day (allows selected semester/date range).
CREATE OR REPLACE VIEW report_club_activity AS
SELECT c.club_id, c.name AS club, e.start_at::date AS event_date,
       COUNT(e.event_id) AS total_events
FROM clubs c
LEFT JOIN events e ON e.club_id = c.club_id
GROUP BY c.club_id, c.name, e.start_at::date;

-- R05. Event attendance rate, using a subquery for registration totals.
CREATE OR REPLACE VIEW report_attendance_rate AS
SELECT e.event_id, e.title,
       ROUND(100.0 * COALESCE(t.attended, 0) / NULLIF(t.confirmed, 0), 2) AS attendance_rate,
       e.club_id, c.name AS club_name, e.start_at,
       COALESCE(t.confirmed, 0) AS confirmed, COALESCE(t.attended, 0) AS attended
FROM events e
JOIN clubs c ON e.club_id = c.club_id
LEFT JOIN (
    SELECT r.event_id, COUNT(*) AS confirmed, COUNT(a.attendance_id) AS attended
    FROM event_registrations r
    LEFT JOIN attendance a ON r.registration_id = a.registration_id
    WHERE r.status = 'confirmed'
    GROUP BY r.event_id
) t ON t.event_id = e.event_id;

-- Trigger: do not overbook. The event row lock serializes registrations
-- under READ COMMITTED. Applies even to direct SQL INSERT/UPDATE.
CREATE OR REPLACE FUNCTION check_registration_capacity()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    max_places INT;
    taken BIGINT;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF (NEW.status IS DISTINCT FROM OLD.status
            OR NEW.event_id IS DISTINCT FROM OLD.event_id
            OR NEW.user_id IS DISTINCT FROM OLD.user_id)
           AND EXISTS (SELECT 1 FROM attendance
                       WHERE registration_id = OLD.registration_id) THEN
            RAISE EXCEPTION 'Registration with attendance cannot be changed.'
                USING ERRCODE = '23514', CONSTRAINT = 'registration_attendance_guard';
        END IF;
    END IF;

    IF NEW.status <> 'confirmed' THEN
        RETURN NEW;
    END IF;

    SELECT capacity INTO max_places
    FROM events WHERE event_id = NEW.event_id FOR UPDATE;

    IF NOT FOUND THEN
        RETURN NEW; -- existing foreign key rejects a missing event
    END IF;

    SELECT COUNT(*) INTO taken
    FROM event_registrations
    WHERE event_id = NEW.event_id AND status = 'confirmed'
      AND registration_id IS DISTINCT FROM NEW.registration_id;

    IF taken >= max_places THEN
        RAISE EXCEPTION 'Event is full.'
          USING ERRCODE = '23514', CONSTRAINT = 'event_registrations_capacity';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_registration_capacity ON event_registrations;
CREATE TRIGGER trg_registration_capacity
BEFORE INSERT OR UPDATE OF event_id, user_id, status ON event_registrations
FOR EACH ROW EXECUTE FUNCTION check_registration_capacity();

-- Guard the reverse operation: reducing event capacity.
CREATE OR REPLACE FUNCTION check_event_capacity()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.capacity < (
        SELECT COUNT(*) FROM event_registrations
        WHERE event_id = NEW.event_id AND status = 'confirmed'
    ) THEN
        RAISE EXCEPTION 'Capacity cannot be lower than confirmed registrations.'
          USING ERRCODE = '23514', CONSTRAINT = 'events_capacity_floor';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_event_capacity ON events;
CREATE TRIGGER trg_event_capacity
BEFORE UPDATE OF capacity ON events
FOR EACH ROW EXECUTE FUNCTION check_event_capacity();

-- Stored function: create or reactivate a registration.
-- Django must check identity, role and event eligibility before calling.
CREATE OR REPLACE FUNCTION register_event(p_event_id INT, p_user_id INT)
RETURNS INT LANGUAGE plpgsql AS $$
DECLARE
    result_id INT;
    old_status VARCHAR(20);
BEGIN
    PERFORM e.event_id
    FROM events e
    JOIN clubs c ON e.club_id = c.club_id
    WHERE e.event_id = p_event_id
      AND e.start_at > CURRENT_TIMESTAMP AND c.status = 'active'
    FOR UPDATE OF e;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Upcoming event not found.' USING ERRCODE = '23514';
    END IF;

    SELECT registration_id, status INTO result_id, old_status
    FROM event_registrations
    WHERE event_id = p_event_id AND user_id = p_user_id;

    IF FOUND THEN
        IF old_status = 'confirmed' THEN
            RAISE EXCEPTION 'Already registered.'
              USING ERRCODE = '23505', CONSTRAINT = 'event_registrations_user_id_event_id_key';
        END IF;
        UPDATE event_registrations SET status = 'confirmed', registered_at = NOW()
        WHERE registration_id = result_id;
    ELSE
        INSERT INTO event_registrations (event_id, user_id)
        VALUES (p_event_id, p_user_id)
        RETURNING registration_id INTO result_id;
    END IF;
    -- Capacity is checked automatically by the trigger.
    RETURN result_id;
END;
$$;

COMMIT;

-- DEMO: select one query at a time in pgAdmin.
SELECT * FROM report_club_members ORDER BY club_id;
SELECT * FROM report_places_left ORDER BY event_id;

-- Student attendance in a selected period. Replace the dates if needed.
SELECT u.user_id, u.name, COALESCE(SUM(r.attended), 0) AS attended
FROM users u
LEFT JOIN report_student_attendance r ON u.user_id = r.user_id
    AND r.event_date >= CURRENT_DATE - 30 AND r.event_date < CURRENT_DATE + 1
WHERE u.role = 'student'
GROUP BY u.user_id, u.name ORDER BY u.user_id;

-- Events per club in a selected period, including clubs with zero events.
SELECT c.club_id, c.name, COALESCE(SUM(r.total_events), 0) AS total_events
FROM clubs c
LEFT JOIN report_club_activity r ON c.club_id = r.club_id
    AND r.event_date >= CURRENT_DATE - 30 AND r.event_date < CURRENT_DATE + 30
GROUP BY c.club_id, c.name ORDER BY total_events DESC, c.club_id;

SELECT * FROM report_attendance_rate ORDER BY event_id;

-- JSONB 1: extract location from event details.
SELECT event_id, title, details ->> 'location' AS location
FROM events
WHERE details ->> 'location' IS NOT NULL
ORDER BY event_id;

-- JSONB 2: find events with the workshop tag.
SELECT event_id, title, details -> 'tags' AS tags
FROM events
WHERE details @> '{"tags":["workshop"]}'::jsonb
ORDER BY event_id;
