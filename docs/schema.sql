-- V1 reference schema for an empty PostgreSQL database.
-- Use Alembic for application databases.
BEGIN;

CREATE TABLE students (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL,
    name text NOT NULL CHECK (btrim(name) <> ''),
    password_hash text,
    google_sub text UNIQUE,
    session_version integer NOT NULL DEFAULT 1 CHECK (session_version > 0),
    CHECK (num_nonnulls(password_hash, google_sub) = 1),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE UNIQUE INDEX students_email ON students (lower(email));

-- Create a student only after email verification or a verified Google sign-in.
CREATE TABLE email_challenges (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL,
    purpose text NOT NULL CHECK (purpose IN ('signup', 'reset')),
    student_id bigint REFERENCES students(id) ON DELETE CASCADE,
    pending_name text,
    pending_password_hash text,
    code_digest bytea NOT NULL,
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
    issued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz,
    CHECK (expires_at > issued_at AND expires_at <= issued_at + interval '5 minutes'),
    CHECK (
        (purpose = 'signup' AND student_id IS NULL AND pending_name IS NOT NULL
            AND btrim(pending_name) <> '' AND pending_password_hash IS NOT NULL)
        OR (purpose = 'reset' AND student_id IS NOT NULL
            AND pending_name IS NULL AND pending_password_hash IS NULL)
    )
);
CREATE UNIQUE INDEX latest_email_challenge
    ON email_challenges (lower(email), purpose) WHERE consumed_at IS NULL;

CREATE TABLE workshops (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL,
    venue text NOT NULL,
    starts_at timestamptz NOT NULL,
    hold_seconds integer NOT NULL DEFAULT 300 CHECK (hold_seconds > 0)
);
CREATE INDEX workshops_schedule ON workshops (starts_at);

CREATE TABLE seats (
    workshop_id bigint NOT NULL REFERENCES workshops(id),
    label text NOT NULL CHECK (btrim(label) <> ''),
    PRIMARY KEY (workshop_id, label)
);

CREATE TABLE reservations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id bigint NOT NULL REFERENCES students(id),
    workshop_id bigint NOT NULL,
    seat_label text NOT NULL,
    held_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'held'
        CHECK (status IN ('held', 'confirmed', 'released', 'expired')),
    confirmed_at timestamptz,
    booking_ref uuid UNIQUE,
    FOREIGN KEY (workshop_id, seat_label) REFERENCES seats(workshop_id, label),
    CHECK (expires_at > held_at),
    CHECK ((status = 'confirmed') = (booking_ref IS NOT NULL)),
    CHECK ((status = 'confirmed') = (confirmed_at IS NOT NULL)),
    CHECK (confirmed_at >= held_at AND confirmed_at < expires_at)
);

-- Before inserting, retire expired holds for this seat or student.
CREATE UNIQUE INDEX one_place_per_seat
    ON reservations (workshop_id, seat_label) WHERE status IN ('held', 'confirmed');
CREATE UNIQUE INDEX one_place_per_student
    ON reservations (workshop_id, student_id) WHERE status IN ('held', 'confirmed');
CREATE INDEX my_bookings ON reservations (student_id, confirmed_at DESC)
    WHERE status = 'confirmed';

-- Short-lived buckets shared by API workers.
CREATE TABLE login_limits (
    bucket text PRIMARY KEY,
    window_end timestamptz NOT NULL,
    attempts integer NOT NULL CHECK (attempts > 0)
);
CREATE INDEX login_limits_expiry ON login_limits (window_end);

CREATE TABLE email_send_log (
    address_key bytea NOT NULL,
    sent_at timestamptz NOT NULL,
    PRIMARY KEY (address_key, sent_at)
);
CREATE INDEX email_send_expiry ON email_send_log (sent_at);
CREATE INDEX challenge_expiry ON email_challenges (expires_at);

COMMIT;
