import sqlite3

import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "tasks.db")
    with TestClient(main.app) as test_client:
        yield test_client


def test_create_task_starts_pending_and_is_listed(client):
    response = client.post(
        "/create-task", json={"title": "Need to go for shopping"}
    )

    assert response.status_code == 201
    task = response.json()
    assert task["title"] == "Need to go for shopping"
    assert task["status"] == "PENDING"
    assert task["start_date"] is None
    assert task["end_date"] is None
    assert client.get("/list-tasks").json() == [task]


def test_create_task_with_planned_dates(client):
    response = client.post(
        "/create-task",
        json={
            "title": "Plan a trip",
            "start_date": "2026-07-10",
            "end_date": "2026-07-15",
        },
    )

    assert response.status_code == 201
    task = response.json()
    assert task["start_date"] == "2026-07-10"
    assert task["end_date"] == "2026-07-15"
    assert client.get("/list-tasks").json() == [task]


def test_create_task_rejects_end_date_before_start_date(client):
    response = client.post(
        "/create-task",
        json={
            "title": "Plan a trip",
            "start_date": "2026-07-15",
            "end_date": "2026-07-10",
        },
    )

    assert response.status_code == 422


def test_initialize_database_adds_dates_to_existing_tasks(tmp_path, monkeypatch):
    database_path = tmp_path / "existing.db"
    monkeypatch.setattr(main, "DATABASE_PATH", database_path)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO tasks (title, status) VALUES (?, ?)",
            ("Existing task", "PENDING"),
        )

    main.initialize_database()

    with main.connect_database() as connection:
        row = connection.execute(
            "SELECT title, start_date, end_date FROM tasks"
        ).fetchone()
    assert tuple(row) == ("Existing task", None, None)


def test_home_page_serves_task_manager(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "What would you like to get done?" in response.text
    assert 'id="start-date"' in response.text
    assert 'id="end-date"' in response.text


@pytest.mark.parametrize("status", ["ONGOING", "COMPLETED"])
def test_non_pending_tasks_cannot_be_deleted(client, status):
    task = client.post("/create-task", json={"title": "Buy groceries"}).json()
    update = client.patch(
        f"/modify-status/{task['id']}", json={"status": status}
    )

    assert update.status_code == 200
    deletion = client.delete(f"/delete-task/{task['id']}")
    assert deletion.status_code == 409
    assert client.get("/list-tasks").json()[0]["status"] == status


def test_pending_task_can_be_deleted(client):
    task = client.post("/create-task", json={"title": "Buy groceries"}).json()

    response = client.delete(f"/delete-task/{task['id']}")

    assert response.status_code == 204
    assert client.get("/list-tasks").json() == []
