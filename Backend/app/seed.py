"""Create local demonstration data in an initialized MongoDB replica set."""

from datetime import date, timedelta

from .database import connect, insert, transaction
from .models import now
from .security import passwords


def seed():
    db = connect()
    try:
        hello = db.command("hello")
        if not all(
            member.split(":")[0] in {"localhost", "127.0.0.1"}
            for member in hello.get("hosts", [])
        ) or not hello.get("hosts"):
            raise SystemExit(
                "Shared demo passwords are supported only on a local replica set"
            )
        if not db.counters.find_one({"_id": "write_lock"}):
            raise SystemExit(
                "Initialize MongoDB with python -m app.database before seeding"
            )
        password_hash = passwords.hash("TaskFlowDemo123!")
        today = date.today()

        def date_at(days):
            return (today + timedelta(days=days)).isoformat()

        def load(session):
            if db.users.find_one({"email": "demo.admin@example.com"}, session=session):
                return False
            users = [
                insert(
                    db,
                    "users",
                    {
                        "name": name,
                        "email": f"demo.{email}@example.com",
                        "role": role,
                        "password_hash": password_hash,
                        "active": True,
                        "created_at": now(),
                    },
                    session,
                )["_id"]
                for name, email, role in [
                    ("Alex Morgan", "admin", "admin"),
                    ("Jordan Lee", "manager", "manager"),
                    ("Sam Rivera", "developer", "developer"),
                    ("Taylor Chen", "taylor", "developer"),
                    ("Jamie Patel", "jamie", "developer"),
                ]
            ]
            projects = [
                insert(
                    db,
                    "projects",
                    {
                        "name": name,
                        "description": description,
                        "manager_id": users[1],
                        "developer_ids": users[2:],
                        "start_date": date_at(-14),
                        "end_date": date_at(days),
                        "status": status,
                        "created_at": now(),
                    },
                    session,
                )["_id"]
                for name, description, days, status in [
                    (
                        "Customer portal",
                        "A streamlined customer experience.",
                        30,
                        "Active",
                    ),
                    (
                        "Mobile experience",
                        "Responsive improvements and accessible navigation.",
                        45,
                        "Active",
                    ),
                    (
                        "Analytics platform",
                        "Reliable reporting and actionable insights.",
                        60,
                        "Planning",
                    ),
                ]
            ]
            samples = [
                ("Design onboarding screens", 0, 2, "High", "In Progress", 3),
                ("Implement authentication API", 0, 3, "Critical", "Completed", -2),
                ("Build dashboard overview", 0, 2, "High", "In Review", 5),
                ("Add profile settings", 0, 4, "Medium", "Pending", 9),
                ("Improve mobile navigation", 1, 2, "High", "In Progress", -1),
                ("Review accessibility states", 1, 3, "Medium", "In Review", 7),
                ("Optimize responsive tables", 1, 4, "Low", "Completed", 2),
                ("Configure reporting endpoints", 2, 3, "Critical", "Pending", 15),
                ("Add charts", 2, 2, "Medium", "Pending", 18),
                ("Document data schema", 2, 4, "Low", "Completed", 20),
            ]
            for title, project, assignee, priority, status, days in samples:
                timestamp = now()
                task = insert(
                    db,
                    "tasks",
                    {
                        "title": title,
                        "description": f"Implement and validate {title.lower()}.",
                        "project_id": projects[project],
                        "assignee_id": users[assignee],
                        "priority": priority,
                        "status": status,
                        "start_date": date_at(-3),
                        "due_date": date_at(days),
                        "created_at": timestamp,
                        "updated_at": timestamp,
                    },
                    session,
                )
                insert(
                    db,
                    "activity_logs",
                    {
                        "task_id": task["_id"],
                        "actor_id": users[1],
                        "action": "created",
                        "detail": "Task created and assigned",
                        "created_at": now(),
                    },
                    session,
                )
                if status != "Pending":
                    insert(
                        db,
                        "activity_logs",
                        {
                            "task_id": task["_id"],
                            "actor_id": users[assignee],
                            "action": "status",
                            "detail": f"Updated task status to {status}",
                            "created_at": now(),
                        },
                        session,
                    )
                    insert(
                        db,
                        "comments",
                        {
                            "task_id": task["_id"],
                            "author_id": users[assignee],
                            "body": "Progress shared with the team.",
                            "created_at": now(),
                        },
                        session,
                    )
            return True

        if transaction(db, load):
            print(
                "Demo workspace created. See README for local demo account credentials."
            )
        else:
            print("Demo workspace already exists")
    finally:
        db.client.close()


if __name__ == "__main__":
    seed()
