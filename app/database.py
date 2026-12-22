import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Iterator, get_args

from app.config import settings
from app.schemas import (
    DEFAULT_PROJECT_NAME,
    NoteType,
    Priority,
    SaveNoteRequest,
    SaveNoteResponse,
)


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


def create_note(
    payload: SaveNoteRequest,
    db_path: str | Path | None = None,
) -> SaveNoteResponse:
    """Persist a reviewed note and its tasks in one transaction."""
    project_name = (payload.project_name or "").strip() or DEFAULT_PROJECT_NAME
    task_ids: list[int] = []

    with get_db(db_path) as connection:
        connection.execute(
            "INSERT INTO projects (name) VALUES (?) ON CONFLICT(name) DO NOTHING",
            (project_name,),
        )
        project = connection.execute(
            "SELECT id FROM projects WHERE name = ? COLLATE NOCASE",
            (project_name,),
        ).fetchone()
        if project is None:
            raise RuntimeError("Project was not available after insert or lookup.")
        project_id = project["id"]

        note_cursor = connection.execute(
            """
            INSERT INTO notes (
                project_id, title, raw_text, summary, note_date, note_type
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                payload.title,
                payload.raw_text,
                payload.summary,
                payload.note_date.isoformat(),
                payload.note_type,
            ),
        )
        note_id = note_cursor.lastrowid

        for item in payload.action_items:
            task_cursor = connection.execute(
                """
                INSERT INTO tasks (
                    note_id,
                    project_id,
                    task,
                    owner,
                    due_date,
                    raw_date_phrase,
                    priority,
                    is_ambiguous,
                    source_quote
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    note_id,
                    project_id,
                    item.task,
                    item.owner,
                    item.due_date.isoformat() if item.due_date else None,
                    item.raw_date_phrase,
                    item.priority,
                    int(item.is_ambiguous),
                    item.source_quote,
                ),
            )
            task_ids.append(task_cursor.lastrowid)

    return SaveNoteResponse(note_id=note_id, task_ids=task_ids)
