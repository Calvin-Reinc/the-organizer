import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Generator, get_args

from app.config import settings
from app.schemas import (
    DEFAULT_PROJECT_NAME,
    NoteType,
    Priority,
    SaveNoteRequest,
    SaveNoteResponse,
    TaskItem,
    TaskListResponse,
    TaskSummary,
    TaskUpdateRequest,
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


def list_tasks(
    *,
    status: str | None = None,
    project_id: int | None = None,
    owner_filter: str | None = None,
    is_ambiguous: bool | None = None,
    due_state: str | None = None,
    db_path: str | Path | None = None,
) -> TaskListResponse:
    """Return filtered tasks with summary counts from the filtered result set."""
    conditions: list[str] = []
    parameters: list[object] = []

    if status is not None:
        conditions.append("t.status = ?")
        parameters.append(status)
    if project_id is not None:
        conditions.append("t.project_id = ?")
        parameters.append(project_id)
    if owner_filter == "me":
        conditions.append("t.owner = ?")
        parameters.append("Me")
    elif owner_filter == "waiting_on":
        conditions.append("t.owner IS NOT NULL AND t.owner != ?")
        parameters.append("Me")
    elif owner_filter == "unassigned":
        conditions.append("t.owner IS NULL")
    if is_ambiguous is not None:
        conditions.append("t.is_ambiguous = ?")
        parameters.append(int(is_ambiguous))
    if due_state == "overdue":
        conditions.append("t.status = 'open' AND t.due_date IS NOT NULL AND t.due_date < ?")
        parameters.append(date.today().isoformat())
    elif due_state == "upcoming":
        conditions.append("t.due_date IS NOT NULL AND t.due_date >= ?")
        parameters.append(date.today().isoformat())
    elif due_state == "no_date":
        conditions.append("t.due_date IS NULL")

    where_sql = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"""
        SELECT
            t.id,
            t.task,
            t.owner,
            t.due_date,
            t.raw_date_phrase,
            t.priority,
            t.is_ambiguous,
            t.status,
            t.source_quote,
            t.project_id,
            p.name AS project_name,
            t.note_id,
            n.title AS note_title,
            t.created_at,
            t.updated_at
        FROM tasks AS t
        JOIN projects AS p ON p.id = t.project_id
        JOIN notes AS n ON n.id = t.note_id
        {where_sql}
        ORDER BY t.id ASC
    """

    with get_db(db_path) as connection:
        rows = connection.execute(query, parameters).fetchall()

    tasks = [_task_item_data(row) for row in rows]

    today = date.today().isoformat()
    summary = TaskSummary(
        total=len(rows),
        done=sum(row["status"] == "done" for row in rows),
        open=sum(row["status"] == "open" for row in rows),
        overdue=sum(
            row["status"] == "open"
            and row["due_date"] is not None
            and row["due_date"] < today
            for row in rows
        ),
        waiting_on=sum(
            row["owner"] is not None and row["owner"] != "Me"
            for row in rows
        ),
        needs_clarification=sum(
            bool(row["is_ambiguous"]) or row["owner"] is None
            for row in rows
        ),
    )

    return TaskListResponse(tasks=tasks, summary=summary)


def _task_item_data(row: sqlite3.Row) -> dict[str, object]:
    return {
        "id": row["id"],
        "task_id": row["id"],
        "task": row["task"],
        "owner": row["owner"],
        "due_date": row["due_date"],
        "raw_date_phrase": row["raw_date_phrase"],
        "priority": row["priority"],
        "is_ambiguous": bool(row["is_ambiguous"]),
        "status": row["status"],
        "source_quote": row["source_quote"],
        "project_id": row["project_id"],
        "project_name": row["project_name"],
        "note_id": row["note_id"],
        "note_title": row["note_title"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def update_task(
    task_id: int,
    payload: TaskUpdateRequest,
    db_path: str | Path | None = None,
) -> TaskItem | None:
    """Update only supplied task fields and return the current task, if it exists."""
    values = payload.model_dump(exclude_unset=True)
    if "due_date" in values and values["due_date"] is not None:
        values["due_date"] = values["due_date"].isoformat()
    if "is_ambiguous" in values and values["is_ambiguous"] is not None:
        values["is_ambiguous"] = int(values["is_ambiguous"])

    with get_db(db_path) as connection:
        cursor = connection.execute("SELECT 1 FROM tasks WHERE id = ?", (task_id,))
        if cursor.fetchone() is None:
            return None

        assignments = ", ".join(f"{field} = ?" for field in values)
        connection.execute(
            f"UPDATE tasks SET {assignments}, updated_at = datetime('now') WHERE id = ?",
            (*values.values(), task_id),
        )
        row = connection.execute(
            """
            SELECT
                t.id, t.task, t.owner, t.due_date, t.raw_date_phrase,
                t.priority, t.is_ambiguous, t.status, t.source_quote,
                t.project_id, p.name AS project_name, t.note_id,
                n.title AS note_title, t.created_at, t.updated_at
            FROM tasks AS t
            JOIN projects AS p ON p.id = t.project_id
            JOIN notes AS n ON n.id = t.note_id
            WHERE t.id = ?
            """,
            (task_id,),
        ).fetchone()

    if row is None:
        return None
    return TaskItem.model_validate(_task_item_data(row))


def delete_task(task_id: int, db_path: str | Path | None = None) -> bool:
    """Delete a task, returning whether a row was removed."""
    with get_db(db_path) as connection:
        cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    return cursor.rowcount > 0


# A descriptive alias for callers that prefer the singular "get" terminology.
get_tasks = list_tasks
