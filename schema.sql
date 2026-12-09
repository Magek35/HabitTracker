CREATE TABLE IF NOT EXISTS habits (
    id             SERIAL PRIMARY KEY,
    name           VARCHAR(100) NOT NULL,
    frequency_type VARCHAR(10) NOT NULL DEFAULT 'daily'
                   CHECK (frequency_type IN ('daily', 'weekdays')),
    weekdays       INTEGER[],
    created_on     DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE IF NOT EXISTS completions (
    id           SERIAL PRIMARY KEY,
    habit_id     INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    completed_on DATE NOT NULL,
    UNIQUE (habit_id, completed_on)
);

CREATE TABLE IF NOT EXISTS goals (
    id            SERIAL PRIMARY KEY,
    habit_id      INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    target_streak INTEGER NOT NULL CHECK (target_streak > 0)
);