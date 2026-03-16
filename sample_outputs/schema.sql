-- ─────────────────────────────────────────────────────────────────────────
-- Peblo AI  —  SQLite Database Schema
-- ─────────────────────────────────────────────────────────────────────────

CREATE TABLE source_documents (
    id          INTEGER     PRIMARY KEY AUTOINCREMENT,
    source_id   TEXT        NOT NULL UNIQUE,
    filename    TEXT        NOT NULL,
    grade       INTEGER,
    subject     TEXT,
    created_at  DATETIME    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE content_chunks (
    id          INTEGER     PRIMARY KEY AUTOINCREMENT,
    chunk_id    TEXT        NOT NULL UNIQUE,
    source_id   TEXT        NOT NULL REFERENCES source_documents(source_id),
    grade       INTEGER,
    subject     TEXT,
    topic       TEXT,
    text        TEXT        NOT NULL
);

CREATE TABLE quiz_questions (
    id          INTEGER     PRIMARY KEY AUTOINCREMENT,
    question_id TEXT        NOT NULL UNIQUE,
    chunk_id    TEXT        NOT NULL REFERENCES content_chunks(chunk_id),
    question    TEXT        NOT NULL,
    type        TEXT        NOT NULL,   -- MCQ | TrueFalse | FillBlank
    options     JSON,                   -- NULL for FillBlank
    answer      TEXT        NOT NULL,
    difficulty  TEXT        NOT NULL,   -- easy | medium | hard
    subject     TEXT,
    topic       TEXT,
    grade       INTEGER,
    created_at  DATETIME    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE student_answers (
    id              INTEGER  PRIMARY KEY AUTOINCREMENT,
    student_id      TEXT     NOT NULL,
    question_id     TEXT     NOT NULL REFERENCES quiz_questions(question_id),
    selected_answer TEXT     NOT NULL,
    is_correct      BOOLEAN  NOT NULL,
    submitted_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE student_profiles (
    id                  INTEGER  PRIMARY KEY AUTOINCREMENT,
    student_id          TEXT     NOT NULL UNIQUE,
    current_difficulty  TEXT     DEFAULT 'easy',
    correct_streak      INTEGER  DEFAULT 0,
    incorrect_streak    INTEGER  DEFAULT 0,
    total_correct       INTEGER  DEFAULT 0,
    total_attempted     INTEGER  DEFAULT 0,
    updated_at          DATETIME DEFAULT CURRENT_TIMESTAMP
);
