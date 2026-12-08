"""Tests for the tasks API endpoints."""
import pytest
import main


@pytest.fixture(autouse=True)
def reset_tasks():
    main.tasks.clear()
    yield
    main.tasks.clear()


def _create(client, title="Check stock"):
    r = client.post("/api/tasks", json={"title": title, "priority": "high", "dueDate": "2025-12-01"})
    assert r.status_code == 201
    return r.json()


def test_get_tasks_empty(client):
    r = client.get("/api/tasks")
    assert r.status_code == 200
    assert r.json() == []


def test_create_task(client):
    t = _create(client)
    assert t["title"] == "Check stock" and t["priority"] == "high"
    assert t["dueDate"] == "2025-12-01" and t["status"] == "pending" and t["id"]
    assert client.get("/api/tasks").json() == [t]


def test_create_task_newest_first(client):
    _create(client, "a"); b = _create(client, "b")
    assert client.get("/api/tasks").json()[0]["id"] == b["id"]


def test_create_task_invalid(client):
    assert client.post("/api/tasks", json={"title": "x"}).status_code == 422


def test_toggle_task(client):
    t = _create(client)
    r = client.patch(f"/api/tasks/{t['id']}")
    assert r.status_code == 200 and r.json()["status"] == "completed"
    assert client.patch(f"/api/tasks/{t['id']}").json()["status"] == "pending"


def test_delete_task(client):
    t = _create(client)
    assert client.delete(f"/api/tasks/{t['id']}").status_code == 200
    assert client.get("/api/tasks").json() == []


def test_unknown_task_404(client):
    assert client.patch("/api/tasks/nope").status_code == 404
    assert client.delete("/api/tasks/nope").status_code == 404
