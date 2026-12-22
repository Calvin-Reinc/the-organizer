import sqlite3
from pathlib import Path

import pytest

from app.database import create_note, get_db, init_db
from app.schemas import SaveNoteRequest


def _save_request(project_name: str | None = "Portfolio") -> SaveNoteRequest:
    return SaveNoteRequest(
        raw_text="Maybe update the portfolio next week.",
        title="Portfolio follow-up",
        project_name=project_name,
        note_date="2026-12-22",
        note_type="brain_dump",
        summary="Review the possible portfolio changes.",
        action_items=[
            {
                "task": "Review the portfolio screenshots",
                "owner": None,
                "due_date": None,
                "raw_date_phrase": "next week",
                "priority": "medium",
                "is_ambiguous": True,
                "source_quote": "Maybe update the portfolio next week.",
            }
        ],
    )


def test_init_db_creates_tables_and_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"

    init_db(db_path)
    init_db(db_path)

    with get_db(db_path) as connection:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert {"projects", "notes", "tasks"} <= tables


def test_database_schema_accepts_schema_note_types(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)

    with get_db(db_path) as connection:
        project_id = connection.execute(
            "INSERT INTO projects (name) VALUES (?)",
            ("General / Unassigned",),
        ).lastrowid
        connection.execute(
            """
            INSERT INTO notes (
                project_id, title, raw_text, summary, note_date, note_type
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (project_id, "Note", "Text", "Summary", "2026-12-22", "auto"),
        )

    with get_db(db_path) as connection:
        note_type = connection.execute("SELECT note_type FROM notes").fetchone()["note_type"]

    assert note_type == "auto"


def test_deleting_note_cascades_to_tasks(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)

    with get_db(db_path) as connection:
        project_id = connection.execute(
            "INSERT INTO projects (name) VALUES (?)",
            ("Portfolio",),
        ).lastrowid
        note_id = connection.execute(
            """
            INSERT INTO notes (
                project_id, title, raw_text, summary, note_date, note_type
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (project_id, "Planning", "Text", "Summary", "2026-12-22", "meeting"),
        ).lastrowid
        connection.execute(
            """
            INSERT INTO tasks (
                note_id, project_id, task, priority, is_ambiguous, source_quote
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (note_id, project_id, "Review scope", "medium", 1, "Maybe review scope."),
        )
        connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))

    with get_db(db_path) as connection:
        task_count = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]

    assert task_count == 0


def test_get_db_rolls_back_failed_transaction(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)

    with pytest.raises(RuntimeError, match="rollback"):
        with get_db(db_path) as connection:
            connection.execute(
                "INSERT INTO projects (name) VALUES (?)",
                ("Uncommitted",),
            )
            raise RuntimeError("rollback")

    with get_db(db_path) as connection:
        project_count = connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0]

    assert project_count == 0


def test_foreign_keys_are_enabled_per_connection(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)

    with pytest.raises(sqlite3.IntegrityError):
        with get_db(db_path) as connection:
            connection.execute(
                """
                INSERT INTO notes (
                    project_id, title, raw_text, summary, note_date, note_type
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (999, "Note", "Text", "Summary", "2026-12-22", "meeting"),
            )


def test_create_note_reuses_case_insensitive_project_and_returns_ids(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)
    with get_db(db_path) as connection:
        connection.execute("INSERT INTO projects (name) VALUES (?)", ("Portfolio",))

    response = create_note(_save_request("portfolio"), db_path)

    assert response.note_id > 0
    assert len(response.task_ids) == 1
    assert response.task_ids[0] > 0
    with get_db(db_path) as connection:
        projects = connection.execute("SELECT name FROM projects").fetchall()
        note = connection.execute("SELECT * FROM notes WHERE id = ?", (response.note_id,)).fetchone()
        task = connection.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (response.task_ids[0],),
        ).fetchone()

    assert [project["name"] for project in projects] == ["Portfolio"]
    assert note["raw_text"] == "Maybe update the portfolio next week."
    assert note["summary"] == "Review the possible portfolio changes."
    assert note["title"] == "Portfolio follow-up"
    assert note["note_date"] == "2026-12-22"
    assert note["note_type"] == "brain_dump"
    assert task["task"] == "Review the portfolio screenshots"
    assert task["owner"] is None
    assert task["due_date"] is None
    assert task["raw_date_phrase"] == "next week"
    assert task["is_ambiguous"] == 1
    assert task["source_quote"] == "Maybe update the portfolio next week."


@pytest.mark.parametrize("project_name", [None, "", "  "])
def test_create_note_defaults_blank_project_name(
    tmp_path: Path,
    project_name: str | None,
) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)

    create_note(_save_request(project_name), db_path)

    with get_db(db_path) as connection:
        project_name_in_db = connection.execute(
            "SELECT name FROM projects"
        ).fetchone()["name"]

    assert project_name_in_db == "General / Unassigned"


def test_create_note_rolls_back_project_note_and_tasks_on_task_failure(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)
    with get_db(db_path) as connection:
        connection.execute(
            """
            CREATE TRIGGER reject_task_insert
            BEFORE INSERT ON tasks
            BEGIN
                SELECT RAISE(ABORT, 'task insert rejected');
            END
            """
        )

    with pytest.raises(sqlite3.IntegrityError, match="task insert rejected"):
        create_note(_save_request(), db_path)

    with get_db(db_path) as connection:
        counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("projects", "notes", "tasks")
        }

    assert counts == {"projects": 0, "notes": 0, "tasks": 0}
