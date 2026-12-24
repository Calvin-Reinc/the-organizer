from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.database as database
import app.main as main_module


@pytest.fixture
def api_client_with_database(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "organiser.db"
    monkeypatch.setattr(main_module, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        main_module,
        "auto_seed_demo_if_empty",
        lambda: None,
    )
    monkeypatch.setattr(
        main_module,
        "create_note",
        lambda payload: database.create_note(payload, db_path),
    )
    monkeypatch.setattr(
        main_module,
        "list_projects",
        lambda: database.list_projects(db_path),
    )
    monkeypatch.setattr(
        main_module,
        "list_notes",
        lambda **filters: database.list_notes(db_path=db_path, **filters),
    )
    monkeypatch.setattr(
        main_module,
        "delete_note",
        lambda note_id: database.delete_note(note_id, db_path),
    )
    monkeypatch.setattr(
        main_module,
        "get_tasks",
        lambda **filters: database.list_tasks(db_path=db_path, **filters),
    )
    monkeypatch.setattr(
        main_module,
        "update_task",
        lambda task_id, payload: database.update_task(task_id, payload, db_path),
    )

    with TestClient(main_module.app) as client:
        yield client


def _save_note(
    client: TestClient,
    *,
    title: str,
    project_name: str,
    raw_text: str,
    action_items: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    response = client.post(
        "/api/notes",
        json={
            "raw_text": raw_text,
            "title": title,
            "project_name": project_name,
            "summary": f"Summary for {title}",
            "action_items": action_items or [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_save_note_endpoint_returns_created_note_and_task_ids(
    monkeypatch,
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "organiser.db"
    monkeypatch.setattr(main_module, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        main_module,
        "auto_seed_demo_if_empty",
        lambda: None,
    )
    monkeypatch.setattr(
        main_module,
        "create_note",
        lambda payload: database.create_note(payload, db_path),
    )

    with TestClient(main_module.app) as client:
        response = client.post(
            "/api/notes",
            json={
                "raw_text": "I'll send the quote tomorrow.",
                "title": "Quote follow-up",
                "project_name": "  ",
                "note_date": "2026-12-22",
                "note_type": "meeting",
                "summary": "Send the quote.",
                "action_items": [
                    {
                        "task": "Send the quote",
                        "owner": "Me",
                        "due_date": "2026-12-23",
                        "raw_date_phrase": "tomorrow",
                        "priority": "high",
                        "is_ambiguous": False,
                        "source_quote": "I'll send the quote tomorrow.",
                    }
                ],
            },
        )

    assert response.status_code == 201
    body = response.json()
    assert body["note_id"] > 0
    assert len(body["task_ids"]) == 1
    assert body["task_ids"][0] > 0


def test_save_note_endpoint_rejects_invalid_request(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "init_db", lambda: None)
    monkeypatch.setattr(main_module, "auto_seed_demo_if_empty", lambda: None)

    with TestClient(main_module.app) as client:
        response = client.post(
            "/api/notes",
            json={
                "raw_text": "   ",
                "title": "Invalid note",
                "summary": "No raw note",
            },
        )

    assert response.status_code == 400


def test_tasks_endpoint_filters_and_rejects_invalid_filters(
    monkeypatch,
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "organiser.db"
    monkeypatch.setattr(main_module, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        main_module,
        "auto_seed_demo_if_empty",
        lambda : database.auto_seed_demo_if_empty(db_path),
    )
    monkeypatch.setattr(
        main_module,
        "create_note",
        lambda payload: database.create_note(payload, db_path),
    )
    monkeypatch.setattr(
        main_module,
        "get_tasks",
        lambda **filters: database.list_tasks(db_path=db_path, **filters),
    )

    with TestClient(main_module.app) as client:
        response = client.post(
            "/api/notes",
            json={
                "raw_text": "Send the quote next week.",
                "title": "Quote",
                "project_name": "Portfolio",
                "note_date": "2026-12-22",
                "note_type": "meeting",
                "summary": "Send a quote.",
                "action_items": [
                    {
                        "task": "Send the quote",
                        "owner": "Me",
                        "due_date": "2026-12-29",
                        "raw_date_phrase": "next week",
                        "priority": "high",
                        "is_ambiguous": False,
                        "source_quote": "Send the quote next week.",
                    }
                ],
            },
        )
        assert response.status_code == 201

        list_response = client.get(
            "/api/tasks",
            params={
                "status": "open",
                "owner_filter": "me",
                "is_ambiguous": "false",
                "due_state": "upcoming",
            },
        )
        invalid_response = client.get("/api/tasks", params={"status": "closed"})

    assert list_response.status_code == 200
    body = list_response.json()
    assert body["summary"]["total"] == 1
    assert body["summary"]["open"] == 1
    assert body["tasks"][0]["task"] == "Send the quote"
    assert body["tasks"][0]["project_name"] == "Portfolio"
    assert body["tasks"][0]["note_title"] == "Quote"
    assert body["tasks"][0]["source_quote"] == "Send the quote next week."
    assert body["tasks"][0]["raw_date_phrase"] == "next week"
    assert invalid_response.status_code == 422


def test_patch_and_delete_task_endpoints(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    monkeypatch.setattr(main_module, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        main_module,
        "auto_seed_demo_if_empty",
        lambda: None,
    )
    monkeypatch.setattr(
        main_module,
        "create_note",
        lambda payload: database.create_note(payload, db_path),
    )
    monkeypatch.setattr(
        main_module,
        "get_tasks",
        lambda **filters: database.list_tasks(db_path=db_path, **filters),
    )
    monkeypatch.setattr(
        main_module,
        "update_task",
        lambda task_id, payload: database.update_task(task_id, payload, db_path),
    )
    monkeypatch.setattr(
        main_module,
        "delete_task",
        lambda task_id: database.delete_task(task_id, db_path),
    )

    with TestClient(main_module.app) as client:
        created = client.post(
            "/api/notes",
            json={
                "raw_text": "Send the quote.",
                "title": "Quote",
                "summary": "Send a quote.",
                "action_items": [
                    {
                        "task": "Send the quote",
                        "is_ambiguous": True,
                        "source_quote": "Send the quote.",
                    }
                ],
            },
        )
        task_id = created.json()["task_ids"][0]
        patched = client.patch(
            f"/api/tasks/{task_id}",
            json={"owner": "Me", "status": "done", "is_ambiguous": False},
        )
        listed = client.get("/api/tasks")
        missing_patch = client.patch("/api/tasks/999", json={"status": "done"})
        invalid_patch = client.patch(f"/api/tasks/{task_id}", json={})
        deleted = client.delete(f"/api/tasks/{task_id}")
        missing_delete = client.delete(f"/api/tasks/{task_id}")
        listed_after_delete = client.get("/api/tasks")

    assert patched.status_code == 200
    assert patched.json()["task"] == "Send the quote"
    assert patched.json()["owner"] == "Me"
    assert patched.json()["status"] == "done"
    assert listed.json()["summary"]["done"] == 1
    assert listed.json()["summary"]["needs_clarification"] == 0
    assert missing_patch.status_code == 404
    assert invalid_patch.status_code == 422
    assert deleted.status_code == 204
    assert missing_delete.status_code == 404
    assert listed_after_delete.json()["summary"]["total"] == 0


def test_patch_task_can_reassign_project(api_client_with_database: TestClient) -> None:
    client = api_client_with_database
    note = _save_note(
        client,
        title="First project task",
        project_name="First project",
        raw_text="Complete the first project task.",
        action_items=[
            {
                "task": "Complete the task",
                "is_ambiguous": False,
                "source_quote": "Complete the first project task.",
            }
        ],
    )
    _save_note(
        client,
        title="Second project note",
        project_name="Second project",
        raw_text="A separate project.",
    )
    projects = client.get("/api/projects").json()["projects"]
    second_project_id = next(
        project["id"] for project in projects if project["name"] == "Second project"
    )

    patched = client.patch(
        f"/api/tasks/{note['task_ids'][0]}",
        json={"project_id": second_project_id},
    )
    invalid_project = client.patch(
        f"/api/tasks/{note['task_ids'][0]}",
        json={"project_id": 999},
    )

    assert patched.status_code == 200
    assert patched.json()["project_id"] == second_project_id
    assert patched.json()["project_name"] == "Second project"
    assert invalid_project.status_code == 404


def test_demo_seed_endpoint_is_repeatable(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "organiser.db"
    monkeypatch.setattr(main_module, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        main_module,
        "auto_seed_demo_if_empty",
        lambda: None,
    )
    monkeypatch.setattr(
        main_module,
        "seed_demo_data",
        lambda: database.seed_demo_data(db_path),
    )
    monkeypatch.setattr(
        main_module,
        "list_notes",
        lambda **filters: database.list_notes(db_path=db_path, **filters),
    )
    monkeypatch.setattr(
        main_module,
        "get_tasks",
        lambda **filters: database.list_tasks(db_path=db_path, **filters),
    )

    with TestClient(main_module.app) as client:
        first = client.post("/api/demo/seed")
        second = client.post("/api/demo/seed")
        notes = client.get("/api/notes")
        tasks = client.get("/api/tasks")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["note_count"] == 3
    assert first.json()["task_count"] == 14
    assert second.json()["notes_created"] == 0
    assert second.json()["tasks_created"] == 0
    assert len(notes.json()["notes"]) == 3
    assert len(tasks.json()["tasks"]) == 14


def test_archive_endpoints_return_empty_lists_and_validate_project_filter(
    api_client_with_database: TestClient,
) -> None:
    projects = api_client_with_database.get("/api/projects")
    notes = api_client_with_database.get("/api/notes")
    unknown_project = api_client_with_database.get(
        "/api/notes",
        params={"project_id": 999},
    )
    invalid_project = api_client_with_database.get(
        "/api/notes",
        params={"project_id": "not-an-integer"},
    )

    assert projects.status_code == 200
    assert projects.json()["projects"] == []
    assert notes.status_code == 200
    assert notes.json()["notes"] == []
    assert unknown_project.status_code == 200
    assert unknown_project.json()["notes"] == []
    assert invalid_project.status_code == 422


def test_project_rollups_cover_task_and_due_date_edge_cases(
    api_client_with_database: TestClient,
) -> None:
    today = date.today()
    tomorrow = (today + timedelta(days=1)).isoformat()
    in_three_days = (today + timedelta(days=3)).isoformat()
    in_five_days = (today + timedelta(days=5)).isoformat()
    yesterday = (today - timedelta(days=1)).isoformat()

    _save_note(
        api_client_with_database,
        title="Empty project note",
        project_name="Empty project",
        raw_text="This note has no action items.",
    )
    _save_note(
        api_client_with_database,
        title="No-date task note",
        project_name="No-date project",
        raw_text="This task has no due date.",
        action_items=[
            {
                "task": "Open task with no date",
                "owner": "Me",
                "is_ambiguous": False,
                "source_quote": "Handle this without a date.",
            }
        ],
    )
    first_note = _save_note(
        api_client_with_database,
        title="Client note one",
        project_name="Client",
        raw_text="First client note.",
        action_items=[
            {
                "task": "Ambiguous and unassigned",
                "due_date": in_three_days,
                "is_ambiguous": True,
                "source_quote": "Maybe handle it.",
            },
            {
                "task": "Done but still needs clarification",
                "due_date": tomorrow,
                "is_ambiguous": True,
                "source_quote": "Maybe do this tomorrow.",
            },
            {
                "task": "Open task without a date",
                "owner": "Me",
                "is_ambiguous": False,
                "source_quote": "Handle this.",
            },
        ],
    )
    second_note = _save_note(
        api_client_with_database,
        title="Client note two",
        project_name="Client",
        raw_text="Second client note.",
        action_items=[
            {
                "task": "Overdue open task",
                "owner": "Me",
                "due_date": yesterday,
                "is_ambiguous": False,
                "source_quote": "This was due yesterday.",
            },
            {
                "task": "Upcoming open task",
                "owner": "Me",
                "due_date": in_five_days,
                "is_ambiguous": False,
                "source_quote": "Handle this later.",
            },
            {
                "task": "Done task with earliest due date",
                "owner": "Me",
                "due_date": tomorrow,
                "is_ambiguous": False,
                "source_quote": "Already completed.",
            },
        ],
    )
    assert len(first_note["task_ids"]) == 3
    assert len(second_note["task_ids"]) == 3

    for note, item_indexes in ((first_note, (1,)), (second_note, (2,))):
        for item_index in item_indexes:
            task_id = note["task_ids"][item_index]
            updated = api_client_with_database.patch(
                f"/api/tasks/{task_id}",
                json={"status": "done"},
            )
            assert updated.status_code == 200

    projects = api_client_with_database.get("/api/projects")
    assert projects.status_code == 200
    projects_by_name = {
        project["name"]: project for project in projects.json()["projects"]
    }
    empty_project = projects_by_name["Empty project"]
    assert empty_project["total_tasks"] == 0
    assert empty_project["done_tasks"] == 0
    assert empty_project["open_tasks"] == 0
    assert empty_project["needs_clarification_count"] == 0
    assert empty_project["note_count"] == 1
    assert empty_project["next_due_date"] is None

    no_date_project = projects_by_name["No-date project"]
    assert no_date_project["total_tasks"] == 1
    assert no_date_project["open_tasks"] == 1
    assert no_date_project["next_due_date"] is None

    client_project = projects_by_name["Client"]
    assert client_project["total_tasks"] == 6
    assert client_project["done_tasks"] == 2
    assert client_project["open_tasks"] == 4
    assert client_project["note_count"] == 2
    assert client_project["needs_clarification_count"] == 2
    assert client_project["next_due_date"] == in_three_days

    for note, item_indexes in ((first_note, (0, 2)), (second_note, (0, 1))):
        for item_index in item_indexes:
            task_id = note["task_ids"][item_index]
            updated = api_client_with_database.patch(
                f"/api/tasks/{task_id}",
                json={"status": "done"},
            )
            assert updated.status_code == 200

    all_done_projects = api_client_with_database.get("/api/projects").json()[
        "projects"
    ]
    client_project = next(
        project for project in all_done_projects if project["name"] == "Client"
    )
    assert client_project["open_tasks"] == 0
    assert client_project["next_due_date"] is None
    assert client_project["needs_clarification_count"] == 2


def test_notes_archive_preserves_text_and_note_delete_only_cascades_its_tasks(
    api_client_with_database: TestClient,
) -> None:
    original_text = (
        'Client said "ship it".\n'
        "Emoji: 🪁\n"
        '<script>alert("not executable")</script>'
    )
    first_note = _save_note(
        api_client_with_database,
        title="First client note",
        project_name="Client",
        raw_text=original_text,
        action_items=[
            {
                "task": "First task",
                "owner": "Me",
                "is_ambiguous": False,
                "source_quote": "First task",
            },
            {
                "task": "Second task",
                "owner": "Me",
                "is_ambiguous": False,
                "source_quote": "Second task",
            },
        ],
    )
    second_note = _save_note(
        api_client_with_database,
        title="Second client note",
        project_name="Client",
        raw_text="Another note in the same project.",
        action_items=[
            {
                "task": "Keep this task",
                "owner": "Me",
                "is_ambiguous": False,
                "source_quote": "Keep this task",
            }
        ],
    )
    empty_note = _save_note(
        api_client_with_database,
        title="Note without actions",
        project_name="Quiet project",
        raw_text="No action items here.",
    )

    client_project_id = next(
        project["id"]
        for project in api_client_with_database.get("/api/projects").json()[
            "projects"
        ]
        if project["name"] == "Client"
    )
    archive_response = api_client_with_database.get(
        "/api/notes",
        params={"project_id": client_project_id},
    )
    assert archive_response.status_code == 200
    archive = archive_response.json()["notes"]
    first_archived = next(
        note for note in archive if note["id"] == first_note["note_id"]
    )
    assert first_archived["raw_text"] == original_text
    assert [item["task"] for item in first_archived["action_items"]] == [
        "First task",
        "Second task",
    ]

    empty_project_id = next(
        project["id"]
        for project in api_client_with_database.get("/api/projects").json()[
            "projects"
        ]
        if project["name"] == "Quiet project"
    )
    empty_project_notes = api_client_with_database.get(
        "/api/notes",
        params={"project_id": empty_project_id},
    ).json()["notes"]
    assert len(empty_project_notes) == 1
    assert empty_project_notes[0]["id"] == empty_note["note_id"]
    assert empty_project_notes[0]["action_items"] == []

    deleted_first = api_client_with_database.delete(
        f"/api/notes/{first_note['note_id']}"
    )
    remaining_tasks = api_client_with_database.get("/api/tasks").json()["tasks"]
    assert deleted_first.status_code == 204
    assert [task["task"] for task in remaining_tasks] == ["Keep this task"]
    remaining_notes = api_client_with_database.get(
        "/api/notes",
        params={"project_id": client_project_id},
    ).json()["notes"]
    assert [note["id"] for note in remaining_notes] == [second_note["note_id"]]

    deleted_last = api_client_with_database.delete(
        f"/api/notes/{second_note['note_id']}"
    )
    repeated_delete = api_client_with_database.delete(
        f"/api/notes/{second_note['note_id']}"
    )
    tasks_after_delete = api_client_with_database.get("/api/tasks").json()["tasks"]
    projects_after_delete = api_client_with_database.get("/api/projects").json()[
        "projects"
    ]
    client_project_after_delete = next(
        project
        for project in projects_after_delete
        if project["id"] == client_project_id
    )
    assert deleted_last.status_code == 204
    assert repeated_delete.status_code == 404
    assert tasks_after_delete == []
    assert client_project_after_delete["total_tasks"] == 0
    assert client_project_after_delete["done_tasks"] == 0
    assert client_project_after_delete["open_tasks"] == 0
    assert client_project_after_delete["needs_clarification_count"] == 0
    assert client_project_after_delete["note_count"] == 0
    assert client_project_after_delete["next_due_date"] is None
