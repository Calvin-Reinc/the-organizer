import sqlite3
import json
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Generator, get_args

from app.config import settings
from app.schemas import (
    DEFAULT_PROJECT_NAME,
    DemoSeedResponse,
    NoteArchiveItem,
    NoteListResponse,
    NoteType,
    Priority,
    ProjectListResponse,
    ProjectSummary,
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


def seed_demo_data(db_path: str | Path | None = None) -> DemoSeedResponse:
    """Load the committed demo fixture once, adding only missing notes/tasks."""
    init_db(db_path)
    fixture_path = Path(__file__).resolve().parent.parent / "samples" / "seed.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    note_payloads = [
        SaveNoteRequest.model_validate(note)
        for note in fixture["notes"]
    ]

    notes_created = 0
    tasks_created = 0
    with get_db(db_path) as connection:
        for payload in note_payloads:
            project_name = (payload.project_name or "").strip() or DEFAULT_PROJECT_NAME
            connection.execute(
                "INSERT INTO projects (name) VALUES (?) ON CONFLICT(name) DO NOTHING",
                (project_name,),
            )
            # tests if the project was created
            project = connection.execute(
                "SELECT id FROM projects WHERE name = ? COLLATE NOCASE",
                (project_name,),
            ).fetchone()
            if project is None:
                raise RuntimeError("Project was not available after fixture insert.")
            project_id = project["id"]

            note = connection.execute(
                """
                SELECT id FROM notes
                WHERE project_id = ?
                  AND title = ?
                  AND raw_text = ?
                  AND note_date = ?
                  AND note_type = ?
                """,
                (
                    project_id,
                    payload.title,
                    payload.raw_text,
                    payload.note_date.isoformat(),
                    payload.note_type,
                ),
            ).fetchone()

            if note is None:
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
                notes_created += 1
            else:
                note_id = note["id"]
                existing_summary = connection.execute(
                    "SELECT summary FROM notes WHERE id = ?",
                    (note_id,),
                ).fetchone()
                if existing_summary is not None and existing_summary["summary"] != payload.summary:
                    connection.execute(
                        "UPDATE notes SET summary = ? WHERE id = ?",
                        (payload.summary, note_id),
                    )

            for item in payload.action_items:
                due_date = item.due_date.isoformat() if item.due_date else None
                existing_task = connection.execute(
                    """
                    SELECT id FROM tasks
                    WHERE note_id = ?
                      AND project_id = ?
                      AND task = ?
                      AND owner IS ?
                      AND due_date IS ?
                      AND raw_date_phrase IS ?
                      AND priority = ?
                      AND is_ambiguous = ?
                      AND source_quote = ?
                    """,
                    (
                        note_id,
                        project_id,
                        item.task,
                        item.owner,
                        due_date,
                        item.raw_date_phrase,
                        item.priority,
                        int(item.is_ambiguous),
                        item.source_quote,
                    ),
                ).fetchone()
                if existing_task is not None:
                    continue
                connection.execute(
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
                        due_date,
                        item.raw_date_phrase,
                        item.priority,
                        int(item.is_ambiguous),
                        item.source_quote,
                    ),
                )
                tasks_created += 1

    with get_db(db_path) as connection:
        note_count = connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        task_count = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]

    return DemoSeedResponse(
        seeded=True,
        notes_created=notes_created,
        tasks_created=tasks_created,
        note_count=note_count,
        task_count=task_count,
    )


def auto_seed_demo_if_empty(db_path: str | Path | None = None) -> DemoSeedResponse | None:
    """Seed the demo fixture only when the database has no notes."""
    init_db(db_path)
    with get_db(db_path) as connection:
        note_count = connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    if note_count != 0:
        return None
    return seed_demo_data(db_path)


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
    # Build the WHERE clause based on the provided filters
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


def list_projects(db_path: str | Path | None = None) -> ProjectListResponse:
    """Return projects with task, clarification, note, and due-date rollups."""
    with get_db(db_path) as connection:
        rows = connection.execute(
            """
            SELECT
                p.id,
                p.name,
                (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id)
                    AS total_tasks,
                (SELECT COUNT(*) FROM tasks t
                 WHERE t.project_id = p.id AND t.status = 'done')
                    AS done_tasks,
                (SELECT COUNT(*) FROM tasks t
                 WHERE t.project_id = p.id AND t.status = 'open')
                    AS open_tasks,
                (SELECT COUNT(*) FROM tasks t
                 WHERE t.project_id = p.id
                   AND (t.is_ambiguous = 1 OR t.owner IS NULL))
                    AS needs_clarification_count,
                (SELECT COUNT(*) FROM notes n WHERE n.project_id = p.id)
                    AS note_count,
                (SELECT MIN(t.due_date) FROM tasks t
                 WHERE t.project_id = p.id
                   AND t.status = 'open'
                   AND t.due_date >= ?)
                    AS next_due_date
            FROM projects p
            ORDER BY p.name COLLATE NOCASE ASC, p.id ASC
            """,
            (date.today().isoformat(),),
        ).fetchall()

    return ProjectListResponse(
        projects=[ProjectSummary.model_validate(dict(row)) for row in rows]
    )


def list_notes(
    *,
    project_id: int | None = None,
    db_path: str | Path | None = None,
) -> NoteListResponse:
    """Return saved notes with their original text and linked action items."""
    where_sql = "WHERE n.project_id = ?" if project_id is not None else ""
    parameters: tuple[object, ...] = (project_id,) if project_id is not None else ()

    with get_db(db_path) as connection:
        rows = connection.execute(
            f"""
            SELECT
                n.id AS archive_note_id,
                n.project_id,
                p.name AS project_name,
                n.title,
                n.raw_text,
                n.summary,
                n.note_date,
                n.note_type,
                n.created_at AS note_created_at,
                t.id,
                t.task,
                t.owner,
                t.due_date,
                t.raw_date_phrase,
                t.priority,
                t.is_ambiguous,
                t.status,
                t.source_quote,
                t.project_id AS task_project_id,
                p.name AS task_project_name,
                t.note_id,
                n.title AS note_title,
                t.created_at,
                t.updated_at
            FROM notes n
            JOIN projects p ON p.id = n.project_id
            LEFT JOIN tasks t ON t.note_id = n.id
            {where_sql}
            ORDER BY n.note_date DESC, n.id DESC, t.id ASC
            """,
            parameters,
        ).fetchall()

    notes_by_id: dict[int, dict[str, object]] = {}
    for row in rows:
        note_id = row["archive_note_id"]
        note = notes_by_id.setdefault(
            note_id,
            {
                "id": note_id,
                "project_id": row["project_id"],
                "project_name": row["project_name"],
                "title": row["title"],
                "raw_text": row["raw_text"],
                "summary": row["summary"],
                "note_date": row["note_date"],
                "note_type": row["note_type"],
                "created_at": row["note_created_at"],
                "action_items": [],
            },
        )
        if row["id"] is not None:
            task_data = {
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
                "project_id": row["task_project_id"],
                "project_name": row["task_project_name"],
                "note_id": row["note_id"],
                "note_title": row["note_title"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            note["action_items"].append(TaskItem.model_validate(task_data))

    return NoteListResponse(
        notes=[
            NoteArchiveItem.model_validate(note)
            for note in notes_by_id.values()
        ]
    )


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


def delete_note(note_id: int, db_path: str | Path | None = None) -> bool:
    """Delete a note, returning whether a row was removed."""
    with get_db(db_path) as connection:
        cursor = connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    return cursor.rowcount > 0


# A descriptive alias for callers that prefer the singular "get" terminology.
get_tasks = list_tasks
