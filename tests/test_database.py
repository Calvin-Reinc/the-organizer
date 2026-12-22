import sqlite3
from pathlib import Path

import pytest

from app.database import get_db, init_db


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
