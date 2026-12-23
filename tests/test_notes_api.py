from pathlib import Path

from fastapi.testclient import TestClient

import app.database as database
import app.main as main_module


def test_save_note_endpoint_returns_created_note_and_task_ids(
    monkeypatch,
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "organiser.db"
    monkeypatch.setattr(main_module, "init_db", lambda: database.init_db(db_path))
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

    with TestClient(main_module.app) as client:
        response = client.post(
            "/api/notes",
            json={
                "raw_text": "   ",
                "title": "Invalid note",
                "summary": "No raw note",
            },
        )

    assert response.status_code == 422


def test_tasks_endpoint_filters_and_rejects_invalid_filters(
    monkeypatch,
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "organiser.db"
    monkeypatch.setattr(main_module, "init_db", lambda: database.init_db(db_path))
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
