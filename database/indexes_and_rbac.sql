-- EXPLAIN BEFORE: capture these two outputs before creating new indexes.
-- Run each separately in pgAdmin. Use the same dataset before and after.
ANALYZE events;
ANALYZE event_registrations;
ANALYZE clubs;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM report_places_left
WHERE start_at < CURRENT_TIMESTAMP + INTERVAL '3 days';

EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, title, details -> 'tags' AS tags
FROM events
WHERE details @> '{"tags":["workshop"]}'::jsonb
ORDER BY event_id;

BEGIN;

-- Six existing foreign-key indexes are created in schema.sql.
CREATE INDEX IF NOT EXISTS idx_events_start_at ON events(start_at);
CREATE INDEX IF NOT EXISTS idx_events_club_start ON events(club_id, start_at);
CREATE INDEX IF NOT EXISTS idx_events_details ON events USING GIN (details);

-- Owner is the existing database/schema owner. The restricted app group
-- has only data permissions, not schema creation or role administration.
-- Run as owner with permission to create roles, in a dedicated project DB.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'club_app') THEN
        CREATE ROLE club_app NOLOGIN;
    END IF;
END;
$$;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO club_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON
    users, categories, clubs, memberships, events,
    event_registrations, announcements, attendance TO club_app;
GRANT USAGE, SELECT ON SEQUENCE
    users_user_id_seq, categories_category_id_seq, clubs_club_id_seq,
    memberships_membership_id_seq, events_event_id_seq,
    event_registrations_registration_id_seq, announcements_announcement_id_seq,
    attendance_attendance_id_seq TO club_app;
GRANT SELECT ON report_club_members, report_places_left,
    report_student_attendance, report_club_activity, report_attendance_rate TO club_app;
REVOKE EXECUTE ON FUNCTION register_event(INT, INT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION register_event(INT, INT) TO club_app;

COMMIT;

ANALYZE events;
ANALYZE event_registrations;
ANALYZE clubs;

-- EXPLAIN AFTER: compare scan type, execution time and shared buffers.
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM report_places_left
WHERE start_at < CURRENT_TIMESTAMP + INTERVAL '3 days';

EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, title, details -> 'tags' AS tags
FROM events
WHERE details @> '{"tags":["workshop"]}'::jsonb
ORDER BY event_id;

-- RBAC verification (expected true, true, false).
SELECT has_table_privilege('club_app', 'public.events', 'SELECT') AS can_read,
       has_table_privilege('club_app', 'public.events', 'INSERT') AS can_insert,
       has_schema_privilege('club_app', 'public', 'CREATE') AS can_create_tables;

-- Create a dedicated login in pgAdmin and grant membership in club_app.
-- Use a real secret via pgAdmin, never a password in Git.
-- Example after creating login club_app_login:
-- GRANT club_app TO club_app_login;
-- Use that login in Django's .env, not the owner.
