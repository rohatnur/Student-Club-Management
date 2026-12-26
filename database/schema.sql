-- Run only in a new, dedicated test database. This rebuild deletes project data.
BEGIN;

DROP FUNCTION IF EXISTS register_event(INT, INT);
DROP TABLE IF EXISTS attendance CASCADE;
DROP TABLE IF EXISTS announcements CASCADE;
DROP TABLE IF EXISTS event_registrations CASCADE;
DROP TABLE IF EXISTS events CASCADE;
DROP TABLE IF EXISTS memberships CASCADE;
DROP TABLE IF EXISTS clubs CASCADE;
DROP TABLE IF EXISTS categories CASCADE;
DROP TABLE IF EXISTS users CASCADE;

CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE,
    password_hash VARCHAR(128) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('student', 'officer', 'admin'))
);

CREATE TABLE categories (
    category_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE clubs (
    club_id SERIAL PRIMARY KEY,
    category_id INT NOT NULL REFERENCES categories(category_id) ON DELETE RESTRICT,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'inactive'))
);

CREATE TABLE memberships (
    membership_id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    club_id INT NOT NULL REFERENCES clubs(club_id) ON DELETE RESTRICT,
    membership_role VARCHAR(20) NOT NULL DEFAULT 'member'
        CHECK (membership_role IN ('member', 'officer')),
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'withdrawn')),
    joined_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (user_id, club_id)
);

CREATE TABLE events (
    event_id SERIAL PRIMARY KEY,
    club_id INT NOT NULL REFERENCES clubs(club_id) ON DELETE RESTRICT,
    title VARCHAR(150) NOT NULL,
    start_at TIMESTAMP NOT NULL,
    end_at TIMESTAMP NOT NULL,
    capacity INT NOT NULL CHECK (capacity > 0),
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT events_details_object CHECK (jsonb_typeof(details) = 'object'),
    CHECK (end_at > start_at)
);

CREATE TABLE event_registrations (
    registration_id SERIAL PRIMARY KEY,
    event_id INT NOT NULL REFERENCES events(event_id) ON DELETE RESTRICT,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    status VARCHAR(20) NOT NULL DEFAULT 'confirmed'
        CHECK (status IN ('confirmed', 'cancelled')),
    registered_at TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, event_id)
);

CREATE TABLE announcements (
    announcement_id SERIAL PRIMARY KEY,
    club_id INT NOT NULL REFERENCES clubs(club_id) ON DELETE RESTRICT,
    author_id INT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    title VARCHAR(150) NOT NULL,
    content TEXT NOT NULL,
    published_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE attendance (
    attendance_id SERIAL PRIMARY KEY,
    registration_id INT NOT NULL UNIQUE
        REFERENCES event_registrations(registration_id) ON DELETE RESTRICT,
    attended_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- foreign key indexes (primary and unique keys are indexed automatically)
CREATE INDEX idx_clubs_category_id ON clubs(category_id);
CREATE INDEX idx_memberships_club_id ON memberships(club_id);
CREATE INDEX idx_events_club_id ON events(club_id);
CREATE INDEX idx_event_registrations_event_id ON event_registrations(event_id);
CREATE INDEX idx_announcements_club_id ON announcements(club_id);
CREATE INDEX idx_announcements_author_id ON announcements(author_id);

COMMIT;
