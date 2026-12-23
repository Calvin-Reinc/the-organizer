import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.database import (
    auto_seed_demo_if_empty,
    create_note,
    delete_task,
    get_db,
    init_db,
    seed_demo_data,
    update_task,
)
from app.schemas import SaveNoteRequest, TaskUpdateRequest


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


def test_list_tasks_filters_and_returns_consistent_summary(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)

    today = date.today()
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
            (project_id, "Follow-up", "Raw text", "Summary", today.isoformat(), "meeting"),
        ).lastrowid
        task_rows = [
            ("Fix homepage", "Me", (today - timedelta(days=1)).isoformat(), 0, "open"),
            ("Send proposal", "Alex", (today + timedelta(days=1)).isoformat(), 1, "open"),
            ("Review scope", None, None, 0, "open"),
            ("Archive notes", "Bob", (today - timedelta(days=2)).isoformat(), 0, "done"),
        ]
        for task, owner, due_date, is_ambiguous, status in task_rows:
            connection.execute(
                """
                INSERT INTO tasks (
                    note_id, project_id, task, owner, due_date,
                    priority, is_ambiguous, status, source_quote
                ) VALUES (?, ?, ?, ?, ?, 'medium', ?, ?, ?)
                """,
                (
                    note_id,
                    project_id,
                    task,
                    owner,
                    due_date,
                    is_ambiguous,
                    status,
                    f"Source: {task}",
                ),
            )

    from app.database import list_tasks

    response = list_tasks(db_path=db_path)

    assert response.summary.total == 4
    assert response.summary.done == 1
    assert response.summary.open == 3
    assert response.summary.overdue == 1
    assert response.summary.waiting_on == 2
    assert response.summary.needs_clarification == 2
    assert all(task.project_name == "Portfolio" for task in response.tasks)
    assert all(task.note_title == "Follow-up" for task in response.tasks)

    overdue = list_tasks(due_state="overdue", db_path=db_path)
    assert [task.task for task in overdue.tasks] == ["Fix homepage"]

    unassigned = list_tasks(owner_filter="unassigned", db_path=db_path)
    assert [task.task for task in unassigned.tasks] == ["Review scope"]

    me_tasks = list_tasks(owner_filter="me", db_path=db_path)
    assert [task.task for task in me_tasks.tasks] == ["Fix homepage"]

    waiting = list_tasks(owner_filter="waiting_on", db_path=db_path)
    assert {task.task for task in waiting.tasks} == {"Send proposal", "Archive notes"}

    ambiguous = list_tasks(is_ambiguous=True, db_path=db_path)
    assert [task.task for task in ambiguous.tasks] == ["Send proposal"]

    no_date = list_tasks(due_state="no_date", db_path=db_path)
    assert [task.task for task in no_date.tasks] == ["Review scope"]


def test_update_task_preserves_unset_fields_and_delete_updates_next_read(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)
    saved = create_note(_save_request(), db_path)
    task_id = saved.task_ids[0]

    updated = update_task(
        task_id,
        TaskUpdateRequest(
            owner="Me",
            due_date="2026-12-31",
            priority="high",
            is_ambiguous=False,
            status="done",
        ),
        db_path,
    )

    assert updated is not None
    assert updated.task == "Review the portfolio screenshots"
    assert updated.owner == "Me"
    assert updated.due_date == date(2026, 12, 31)
    assert updated.raw_date_phrase == "next week"
    assert updated.priority == "high"
    assert updated.is_ambiguous is False
    assert updated.status == "done"

    from app.database import list_tasks

    listed = list_tasks(db_path=db_path)
    assert listed.summary.total == 1
    assert listed.summary.done == 1
    assert listed.summary.open == 0

    cleared = update_task(
        task_id,
        TaskUpdateRequest(owner=None, due_date=None),
        db_path,
    )
    assert cleared is not None
    assert cleared.owner is None
    assert cleared.due_date is None
    assert list_tasks(db_path=db_path).summary.needs_clarification == 1

    assert delete_task(task_id, db_path) is True
    assert delete_task(task_id, db_path) is False
    listed_after_delete = list_tasks(db_path=db_path)
    assert listed_after_delete.tasks == []
    assert listed_after_delete.summary.total == 0


def test_update_task_returns_none_for_missing_id(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    init_db(db_path)

    assert update_task(999, TaskUpdateRequest(status="done"), db_path) is None


def test_seed_demo_data_loads_fixture_and_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"

    first = seed_demo_data(db_path)
    second = seed_demo_data(db_path)

    assert first.seeded is True
    assert first.note_count == 3
    assert first.task_count == 14
    assert first.notes_created == 3
    assert first.tasks_created == 14
    assert second.notes_created == 0
    assert second.tasks_created == 0
    assert second.note_count == 3
    assert second.task_count == 14

    with get_db(db_path) as connection:
        notes = connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        tasks = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]

    assert notes == 3
    assert tasks == 14


def test_auto_seed_only_runs_for_an_empty_database(tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"

    seeded = auto_seed_demo_if_empty(db_path)
    assert seeded is not None
    assert seeded.note_count == 3

    create_note(_save_request("Custom project"), db_path)
    not_seeded = auto_seed_demo_if_empty(db_path)

    assert not_seeded is None
