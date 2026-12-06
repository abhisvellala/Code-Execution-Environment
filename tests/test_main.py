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
    assert client.get("/list-tasks").json() == [task]


def test_home_page_serves_task_manager(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "What would you like to get done?" in response.text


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
