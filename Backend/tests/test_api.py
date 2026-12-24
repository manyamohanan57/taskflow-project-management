import os
from datetime import date, timedelta
from uuid import uuid4

import pytest
from app.database import connect, initialize_database
from app.main import app
from app.security import decrypt_cookie
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    uri = os.getenv("TEST_MONGODB_URI")
    if not uri:
        pytest.fail(
            "Set TEST_MONGODB_URI to a dedicated MongoDB replica set before running API tests"
        )
    name = f"taskflow_test_{uuid4().hex}"
    monkeypatch.setenv("MONGODB_URI", uri)
    monkeypatch.setenv("MONGODB_DATABASE", name)
    monkeypatch.setenv("JWT_SECRET", "test-only-signing-key-0123456789-abcdefgh")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "Password123!")
    monkeypatch.setenv("SMTP_HOST", "")
    db = connect(uri, name)
    try:
        initialize_database(db)
        with TestClient(app) as test_client:
            yield test_client
    finally:
        db.client.drop_database(name)
        db.client.close()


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
    admin, manager, _, outsider, data, project, _, _ = workspace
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


def test_login_marks_cookie_secure_when_configured(client, monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "true")
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "Password123!"},
    )

    assert response.status_code == 200
    set_cookie = response.headers["set-cookie"]
    cookie = set_cookie.lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=strict" in cookie
    cookie_value = set_cookie.split(";", 1)[0].split("=", 1)[1]
    assert decrypt_cookie(cookie_value) == response.json()["access_token"]


def test_mongo_project_delete_cascades_to_task_history(client, workspace):
    admin, manager, developer, _, _, project, data, _ = workspace
    task = create_task(client, manager, data)
    assert (
        client.post(
            f"/api/tasks/{task}/comments",
            headers=developer,
            json={"body": "Progress recorded"},
        ).status_code
        == 201
    )

    db = client.app.state.db
    assert db.comments.count_documents({"task_id": task}) == 1
    assert db.activity_logs.count_documents({"task_id": task}) == 2
    assert client.delete(f"/api/projects/{project}", headers=admin).status_code == 204
    assert db.tasks.count_documents({"project_id": project}) == 0
    assert db.comments.count_documents({"task_id": task}) == 0
    assert db.activity_logs.count_documents({"task_id": task}) == 0


def test_admin_filters_accounts_by_status_and_role(client, workspace):
    admin, _, developer, _, _, _, _, outsider = workspace
    response = client.patch(
        f"/api/users/{outsider}",
        headers=admin,
        json={"name": "Outsider", "role": "developer", "active": False},
    )
    assert response.status_code == 200

    inactive = client.get("/api/users?role=developer&active=false", headers=admin)
    assert [account["id"] for account in inactive.json()["items"]] == [outsider]
    active = client.get("/api/users?role=developer&active=true", headers=admin)
    assert active.json()["total"] == 1
    assert client.get("/api/users?active=false", headers=developer).status_code == 403
    assert client.get("/api/users?active=invalid", headers=admin).status_code == 422


def test_assignee_filter_and_dashboard_respect_role_scope(client, workspace):
    admin, manager, developer, _, _, _, data, _ = workspace
    task = create_task(client, manager, data)
    assignee_id = data["assignee_id"]
    response = client.get(f"/api/tasks?assignee_id={assignee_id}", headers=admin)
    assert [item["id"] for item in response.json()["items"]] == [task]

    outsider = user(client, admin, "Unassigned", "developer")
    outsider_auth = login(client, "unassigned@example.com")
    assert (
        client.get(
            f"/api/tasks?assignee_id={assignee_id}", headers=outsider_auth
        ).json()["total"]
        == 0
    )
    assert (
        client.get(f"/api/tasks?assignee_id={outsider}", headers=developer).json()[
            "total"
        ]
        == 0
    )

    summary = client.get("/api/dashboard", headers=admin).json()
    assert summary["user_counts"] == {
        "total": 5,
        "admin": 1,
        "manager": 1,
        "developer": 3,
    }
    assert summary["team"] == [
        {
            "id": assignee_id,
            "name": "Developer",
            "total": 1,
            "pending": 1,
            "in_progress": 0,
            "in_review": 0,
            "completed": 0,
            "overdue": 1,
            "completion_percentage": 0.0,
        }
    ]
    assert client.get("/api/dashboard", headers=manager).json()["user_counts"] is None
    assert client.get("/api/dashboard", headers=developer).json()["user_counts"] is None


def test_logout_revokes_the_bearer_token_and_leaves_other_sessions_valid(client):
    credentials = {"email": "admin@example.com", "password": "Password123!"}
    first = client.post("/api/auth/login", json=credentials).json()["access_token"]
    second = client.post("/api/auth/login", json=credentials).json()["access_token"]
    first_headers = {"Authorization": f"Bearer {first}"}
    second_headers = {"Authorization": f"Bearer {second}"}

    assert client.get("/api/auth/me", headers=first_headers).status_code == 200
    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert client.get("/api/auth/me", headers=second_headers).status_code == 401
    assert client.get("/api/auth/me", headers=first_headers).status_code == 200
    assert client.post("/api/auth/logout", headers=first_headers).status_code == 200
    assert client.get("/api/auth/me", headers=first_headers).status_code == 401


def test_sign_in_queues_and_delivers_email_to_registered_address(client, monkeypatch):
    from email import policy
    from email.parser import BytesParser
    from queue import Queue
    from socketserver import StreamRequestHandler, TCPServer
    from threading import Thread

    from app.email_delivery import SMTPSettings, deliver_next

    received = Queue()

    class MailSink(StreamRequestHandler):
        def handle(self):
            self.wfile.write(b"220 local TaskFlow mail test\r\n")
            for line in self.rfile:
                command = line.upper()
                if command.startswith(b"DATA"):
                    self.wfile.write(b"354 Send message\r\n")
                    data = bytearray()
                    for part in self.rfile:
                        if part == b".\r\n":
                            break
                        data.extend(part)
                    received.put(BytesParser(policy=policy.default).parsebytes(data))
                    self.wfile.write(b"250 Accepted\r\n")
                elif command.startswith(b"QUIT"):
                    self.wfile.write(b"221 Goodbye\r\n")
                    break
                else:
                    self.wfile.write(b"250 OK\r\n")

    monkeypatch.setattr(client.app.state, "sign_in_mail_enabled", True)
    db = client.app.state.db
    credentials = {"email": "owner@example.com", "password": "OwnerPassword123!"}
    assert (
        client.post(
            "/api/auth/register", json=credentials | {"name": "Mail Owner"}
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/auth/login", json=credentials | {"password": "incorrect"}
        ).status_code
        == 401
    )
    assert db.sign_in_emails.count_documents({}) == 0

    response = client.post("/api/auth/login", json=credentials)
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "developer"
    assert db.sign_in_emails.count_documents({"recipient": credentials["email"]}) == 1

    with TCPServer(("127.0.0.1", 0), MailSink) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            settings = SMTPSettings(
                "127.0.0.1",
                server.server_address[1],
                "local",
                "taskflow@example.com",
                "",
                "",
            )
            assert deliver_next(db, settings)
            message = received.get(timeout=3)
        finally:
            server.shutdown()
            thread.join()

    assert message["To"] == credentials["email"]
    assert message["Subject"] == "Successful sign-in to TaskFlow"
    assert "successfully signed in" in message.get_content()
    assert credentials["password"] not in message.get_content()
    assert db.sign_in_emails.count_documents({}) == 0


def test_signup_saves_private_international_phone_and_validates_password(client):
    account = {
        "name": "John Doe",
        "email": "john.doe@example.com",
        "phone": "+919876543210",
        "password": "Abc7!",
    }
    for invalid in (
        {"password": "Ab7!"},
        {"password": "lowercase7!!"},
        {"password": "LongPassword!"},
        {"password": "LongPassword7"},
        {"phone": "9876543210"},
    ):
        rejected = client.post("/api/auth/register", json=account | invalid)
        assert rejected.status_code == 422, rejected.text

    response = client.post("/api/auth/register", json=account)
    assert response.status_code == 201, response.text
    assert response.json()["name"] == "John Doe"
    assert response.json()["role"] == "developer"
    assert "phone" not in response.json()
    saved = client.app.state.db.users.find_one({"email": account["email"]})
    assert saved["phone"] == account["phone"]
    credentials = {"email": account["email"], "password": account["password"]}
    login_response = client.post("/api/auth/login", json=credentials)
    assert login_response.status_code == 200
    assert "phone" not in login_response.json()["user"]
