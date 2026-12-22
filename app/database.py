import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Iterator, get_args

from app.config import settings
from app.schemas import NoteType, Priority


_NOTE_TYPES_SQL = ", ".join(f"'{value}'" for value in get_args(NoteType))
_PRIORITIES_SQL = ", ".join(f"'{value}'" for value in get_args(Priority))

SCHEMA_SQL = f"""
CREATE TABLE IF NOT EXISTS projects (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    title      TEXT NOT NULL,
    raw_text   TEXT NOT NULL,
    summary    TEXT NOT NULL,
    note_date  TEXT NOT NULL,
    note_type  TEXT NOT NULL CHECK (note_type IN ({_NOTE_TYPES_SQL})),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    note_id         INTEGER NOT NULL,
    project_id      INTEGER NOT NULL,
    task            TEXT NOT NULL,
    owner           TEXT,
    due_date        TEXT,
    raw_date_phrase TEXT,
    priority        TEXT NOT NULL CHECK (priority IN ({_PRIORITIES_SQL})),
    is_ambiguous    INTEGER NOT NULL CHECK (is_ambiguous IN (0, 1)),
    status          TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done')),
    source_quote    TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (note_id) REFERENCES notes(id) ON DELETE CASCADE,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_notes_project_id ON notes(project_id);
CREATE INDEX IF NOT EXISTS idx_tasks_note_id ON tasks(note_id);
CREATE INDEX IF NOT EXISTS idx_tasks_project_id ON tasks(project_id);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_due_date ON tasks(due_date);
"""


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled and named rows."""
    target = Path(db_path) if db_path is not None else Path(settings.database_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(target), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection



@contextmanager
def get_db(db_path: str | Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    """Commit on success; roll back and re-raise on failure."""
    connection = get_connection(db_path)
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(db_path: str | Path | None = None) -> None:
    """Create the database tables and indexes if they do not exist."""
    with get_db(db_path) as connection:
        connection.executescript(SCHEMA_SQL)
