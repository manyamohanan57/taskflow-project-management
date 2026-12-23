import os
from datetime import date, timedelta

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET"] = "test-only-signing-key-0123456789-abcdefgh"
os.environ["ADMIN_EMAIL"] = "admin@example.com"
os.environ["ADMIN_PASSWORD"] = "Password123!"

import pytest
from fastapi.testclient import TestClient
from app.database import Base, engine
from app.main import app
from sqlalchemy import text


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    with TestClient(app) as client:
        yield client


def login(client, email="admin@example.com"):
    response = client.post(
        "/api/auth/login", json={"email": email, "password": "Password123!"}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def user(client, headers, name, role):
    response = client.post(
        "/api/users",
        headers=headers,
        json={
            "name": name,
            "email": f"{name.lower()}@example.com",
            "password": "Password123!",
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def workspace(client):
    admin = login(client)
    manager = user(client, admin, "Manager", "manager")
    dev = user(client, admin, "Developer", "developer")
    outsider = user(client, admin, "Outsider", "developer")
    today = date.today()
    project_data = {
        "name": "Portal",
        "description": "Team portal",
        "manager_id": manager,
        "developer_ids": [dev],
        "start_date": str(today),
        "end_date": str(today + timedelta(days=30)),
        "status": "Active",
    }
    response = client.post("/api/projects", headers=admin, json=project_data)
    assert response.status_code == 201, response.text
    project = response.json()["id"]
    manager_auth = login(client, "manager@example.com")
    developer_auth = login(client, "developer@example.com")
    outsider_auth = login(client, "outsider@example.com")
    task_data = {
        "title": "Build API",
        "description": "Implement endpoints",
        "project_id": project,
        "assignee_id": dev,
        "priority": "High",
        "start_date": str(today - timedelta(days=3)),
        "due_date": str(today - timedelta(days=1)),
    }
    return (
        admin,
        manager_auth,
        developer_auth,
        outsider_auth,
        project_data,
        project,
        task_data,
        outsider,
    )


def create_task(client, manager, data):
    response = client.post("/api/tasks", headers=manager, json=data)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_authentication_registration_and_duplicate(client):
    assert client.get("/api/dashboard").status_code == 401
    data = {
        "name": "Jane Developer",
        "email": "jane@example.com",
        "password": "Password123!",
    }
    assert (
        client.post("/api/auth/register", json=data | {"role": "admin"}).status_code
        == 422
    )
    assert client.post("/api/auth/register", json=data).json()["role"] == "developer"
    assert client.post("/api/auth/register", json=data).status_code == 409
    assert (
        client.post(
            "/api/auth/login", json={"email": data["email"], "password": "wrong"}
        ).status_code
        == 401
    )
    headers = login(client, data["email"])
    assert "password_hash" not in client.get("/api/auth/me", headers=headers).json()
    assert client.get("/api/users", headers=headers).status_code == 403


def test_project_crud_and_scope(client, workspace):
    admin, manager, developer, outsider, data, project, _, _ = workspace
    assert client.get("/api/projects", headers=manager).json()["total"] == 1
    assert client.get(f"/api/projects/{project}", headers=outsider).status_code == 404
    assert (
        client.put(f"/api/projects/{project}", headers=manager, json=data).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/projects/{project}",
            headers=admin,
            json=data | {"name": "New portal"},
        ).json()["name"]
        == "New portal"
    )
    assert client.delete(f"/api/projects/{project}", headers=admin).status_code == 204
    assert client.get(f"/api/projects/{project}", headers=admin).status_code == 404


def test_task_crud_and_search(client, workspace):
    _, manager, _, _, _, _, data, _ = workspace
    task = create_task(client, manager, data)
    updated = client.put(
        f"/api/tasks/{task}", headers=manager, json=data | {"title": "Build UI"}
    )
    assert updated.json()["title"] == "Build UI"
    assert (
        client.get(
            "/api/tasks?search=UI&priority=High&overdue=true", headers=manager
        ).json()["total"]
        == 1
    )
    assert client.delete(f"/api/tasks/{task}", headers=manager).status_code == 204


def test_assignment_and_validation(client, workspace):
    _, manager, _, _, _, _, data, outsider = workspace
    assert (
        client.post(
            "/api/tasks", headers=manager, json=data | {"assignee_id": outsider}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/tasks", headers=manager, json=data | {"priority": "Unknown"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/tasks", headers=manager, json=data | {"due_date": "2000-01-01"}
        ).status_code
        == 422
    )


def test_private_task_access(client, workspace):
    _, manager, developer, outsider, _, _, data, _ = workspace
    task = create_task(client, manager, data)
    for path in (
        f"/api/tasks/{task}",
        f"/api/tasks/{task}/comments",
        f"/api/tasks/{task}/activity",
    ):
        assert client.get(path, headers=outsider).status_code == 404
    assert (
        client.patch(
            f"/api/tasks/{task}/status",
            headers=outsider,
            json={"status": "In Progress"},
        ).status_code
        == 404
    )
    assert (
        client.put(f"/api/tasks/{task}", headers=developer, json=data).status_code
        == 403
    )
    assert client.get("/api/tasks", headers=outsider).json()["total"] == 0


def test_review_comments_activity_analytics(client, workspace):
    admin, manager, developer, _, _, _, data, _ = workspace
    task = create_task(client, manager, data)
    url = f"/api/tasks/{task}/status"
    assert (
        client.patch(url, headers=developer, json={"status": "Completed"}).status_code
        == 422
    )
    assert (
        client.patch(url, headers=developer, json={"status": "In Progress"}).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/tasks/{task}/comments",
            headers=developer,
            json={"body": "Ready for review"},
        ).status_code
        == 201
    )
    assert (
        client.patch(url, headers=developer, json={"status": "In Review"}).status_code
        == 200
    )
    assert (
        client.patch(url, headers=manager, json={"status": "Completed"}).status_code
        == 200
    )
    activity = client.get(
        f"/api/tasks/{task}/activity?page_size=2", headers=manager
    ).json()
    assert (
        activity["total"] >= 4
        and len(activity["items"]) == 2
        and activity["items"][0]["actor_name"] == "Manager"
    )
    assert (
        client.get(f"/api/tasks/{task}/comments", headers=admin).json()["items"][0][
            "body"
        ]
        == "Ready for review"
    )
    dashboard = client.get("/api/dashboard", headers=developer).json()
    assert (
        dashboard["completed"] == 1
        and dashboard["completion_percentage"] == 100
        and dashboard["overdue"] == 0
    )


def test_reassignment_records_history_and_changes_access(client, workspace):
    admin, manager, developer, outsider_auth, project_data, project, data, outsider = (
        workspace
    )
    task = create_task(client, manager, data)
    assert (
        client.put(
            f"/api/projects/{project}",
            headers=admin,
            json=project_data | {"developer_ids": [outsider]},
        ).status_code
        == 409
    )
    assert (
        client.put(
            f"/api/projects/{project}",
            headers=admin,
            json=project_data | {"developer_ids": [data["assignee_id"], outsider]},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/tasks/{task}", headers=manager, json=data | {"assignee_id": outsider}
        ).status_code
        == 200
    )
    assert client.get(f"/api/tasks/{task}", headers=developer).status_code == 404
    assert client.get(f"/api/tasks/{task}", headers=outsider_auth).status_code == 200
    history = client.get(f"/api/tasks/{task}/activity", headers=outsider_auth).json()[
        "items"
    ]
    assert (
        history[0]["action"] == "assignment" and history[0]["actor_name"] == "Manager"
    )
    assert client.delete(f"/api/projects/{project}", headers=admin).status_code == 204
    assert client.get(f"/api/tasks/{task}", headers=admin).status_code == 404


def test_manager_scope_and_cookie_logout(client, workspace):
    admin, manager, _, _, project_data, project, data, _ = workspace
    task = create_task(client, manager, data)
    other = user(client, admin, "OtherManager", "manager")
    other_auth = login(client, "othermanager@example.com")
    assert client.get(f"/api/projects/{project}", headers=other_auth).status_code == 404
    assert client.get(f"/api/tasks/{task}", headers=other_auth).status_code == 404
    assert client.post("/api/tasks", headers=other_auth, json=data).status_code == 404
    assert (
        client.post(
            "/api/projects",
            headers=admin,
            json=project_data | {"name": "Other project", "manager_id": other},
        ).status_code
        == 201
    )
    assert (
        client.get("/api/projects?page=1&page_size=1", headers=admin).json()["total"]
        == 2
    )
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
