-- Run only READ queries in pgAdmin connected to the SAME database as DB_NAME.
-- After each UI operation, run its SELECT again (F5).
SELECT current_database(), current_user, inet_server_addr(), inet_server_port();

-- Q1: Verify all eight project tables after schema deployment.
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY table_name;

-- Q2: Verify seed counts (expected total: 210).
SELECT 'users' AS table_name, COUNT(*) AS rows FROM users
UNION ALL SELECT 'categories', COUNT(*) FROM categories
UNION ALL SELECT 'clubs', COUNT(*) FROM clubs
UNION ALL SELECT 'memberships', COUNT(*) FROM memberships
UNION ALL SELECT 'events', COUNT(*) FROM events
UNION ALL SELECT 'event_registrations', COUNT(*) FROM event_registrations
UNION ALL SELECT 'announcements', COUNT(*) FROM announcements
UNION ALL SELECT 'attendance', COUNT(*) FROM attendance;

-- Q6: Demo category: create "Review Culture", rename to "Review Culture Updated", delete.
SELECT category_id, name FROM categories
WHERE name IN ('Review Culture', 'Review Culture Updated') ORDER BY category_id;

-- User CRUD (never display password hashes).
SELECT user_id, name, email, role FROM users
WHERE email = 'review.student@example.test';

-- Club CRUD.
SELECT c.club_id, c.name, cat.name AS category, c.status
FROM clubs c JOIN categories cat ON c.category_id = cat.category_id
WHERE c.name = 'Review Club';

-- M:N: student1 applies to Music Club; officer1 approves; admin deletes.
SELECT m.membership_id, u.email, c.name AS club, m.membership_role, m.status
FROM memberships m
JOIN users u ON m.user_id = u.user_id
JOIN clubs c ON m.club_id = c.club_id
WHERE u.email = 'student1@example.com' AND c.name = 'Music Club';

-- Event CRUD. Adjust title to your UI example.
SELECT e.event_id, e.title, c.name AS club, e.start_at, e.end_at, e.capacity
FROM events e JOIN clubs c ON e.club_id = c.club_id
WHERE e.title = 'Review Workshop';

-- Q5: duplicate-email denial should leave exactly ONE row.
SELECT COUNT(*) AS matching_users FROM users WHERE email = 'admin@example.com';
