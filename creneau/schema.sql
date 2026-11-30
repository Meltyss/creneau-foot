CREATE TABLE IF NOT EXISTS pitch (
    id          INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL UNIQUE,
    surface     TEXT    NOT NULL,
    day_price   INTEGER NOT NULL CHECK (day_price > 0),
    night_price INTEGER NOT NULL CHECK (night_price > 0)
);

CREATE TABLE IF NOT EXISTS booking (
    id            INTEGER PRIMARY KEY,
    reference     TEXT    NOT NULL UNIQUE,
    pitch_id      INTEGER NOT NULL REFERENCES pitch (id),
    -- Venue local time, 'YYYY-MM-DD HH:MM'. Sorts chronologically as text.
    starts_at     TEXT    NOT NULL,
    kind          TEXT    NOT NULL CHECK (kind IN ('player', 'blocked')),
    -- Player's name, or the reason the manager blocked the slot.
    label         TEXT    NOT NULL,
    phone         TEXT,
    -- Copied at booking time: changing a pitch's price must not rewrite history.
    price         INTEGER NOT NULL CHECK (price >= 0),
    created_at    TEXT    NOT NULL,
    paid_at       TEXT,
    cancelled_at  TEXT,
    CHECK (kind = 'blocked' OR phone IS NOT NULL)
);

-- The rule that matters most, enforced by the database itself: a slot holds at
-- most one active booking, however many requests arrive at the same moment.
CREATE UNIQUE INDEX IF NOT EXISTS booking_one_per_slot
    ON booking (pitch_id, starts_at) WHERE cancelled_at IS NULL;

CREATE INDEX IF NOT EXISTS booking_by_phone
    ON booking (phone, starts_at) WHERE cancelled_at IS NULL;

CREATE INDEX IF NOT EXISTS booking_by_start ON booking (starts_at);

CREATE TABLE IF NOT EXISTS manager (
    id            INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

-- Failed and in-progress logins; cleared on success.
CREATE TABLE IF NOT EXISTS login_attempt (
    username TEXT NOT NULL,
    address  TEXT NOT NULL,
    tried_at TEXT NOT NULL
);
