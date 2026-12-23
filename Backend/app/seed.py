"""Optional sample workspace for local assessment demonstrations."""

from datetime import date, timedelta

from sqlalchemy import select

from .database import SessionLocal, migrate_database
from .models import ActivityLog, Comment, Project, ProjectMember, Task, User
from .security import passwords


def seed():
    migrate_database()
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == "demo.admin@example.com")):
            print("Demo workspace already exists")
            return
        people = [
            ("Alex Morgan", "demo.admin@example.com", "admin"),
            ("Jordan Lee", "demo.manager@example.com", "manager"),
            ("Sam Rivera", "demo.developer@example.com", "developer"),
            ("Taylor Chen", "demo.taylor@example.com", "developer"),
            ("Jamie Patel", "demo.jamie@example.com", "developer"),
        ]
        users = [
            User(
                name=name,
                email=email,
                role=role,
                password_hash=passwords.hash("TaskFlowDemo123!"),
            )
            for name, email, role in people
        ]
        db.add_all(users)
        db.flush()
        today = date.today()
        projects = [
            Project(
                name=name,
                description=description,
                manager_id=users[1].id,
                start_date=today - timedelta(days=14),
                end_date=today + timedelta(days=days),
                status=status,
            )
            for name, description, days, status in [
                (
                    "Customer portal",
                    "A streamlined customer experience with account management and support workflows.",
                    30,
                    "Active",
                ),
                (
                    "Mobile experience",
                    "Responsive improvements and a consistent interface across devices.",
                    45,
                    "Active",
                ),
                (
                    "Analytics platform",
                    "Reliable reporting and actionable product insights for the team.",
                    60,
                    "Planning",
                ),
            ]
        ]
        db.add_all(projects)
        db.flush()
        for project in projects:
            db.add_all(
                [
                    ProjectMember(project_id=project.id, user_id=user.id)
                    for user in users[2:]
                ]
            )
        samples = [
            ("Design onboarding screens", 0, 2, "High", "In Progress", 3),
            ("Implement authentication API", 0, 3, "Critical", "Completed", -2),
            ("Build dashboard overview", 0, 2, "High", "In Review", 5),
            ("Add profile settings", 0, 4, "Medium", "Pending", 9),
            ("Improve mobile navigation", 1, 2, "High", "In Progress", -1),
            ("Review accessibility states", 1, 3, "Medium", "In Review", 7),
            ("Optimize responsive tables", 1, 4, "Low", "Completed", 2),
            ("Configure reporting endpoints", 2, 3, "Critical", "Pending", 15),
            ("Create chart components", 2, 2, "Medium", "Pending", 18),
            ("Document data schema", 2, 4, "Low", "Completed", 20),
        ]
        for title, project, assignee, priority, status, days in samples:
            task = Task(
                title=title,
                description=f"Complete the {title.lower()} work, validate the result, and share progress with the project team.",
                project_id=projects[project].id,
                assignee_id=users[assignee].id,
                priority=priority,
                status=status,
                start_date=today - timedelta(days=7),
                due_date=today + timedelta(days=days),
            )
            db.add(task)
            db.flush()
            db.add(
                ActivityLog(
                    task_id=task.id,
                    actor_id=users[1].id,
                    action="created",
                    detail=f"Assigned to {users[assignee].name}",
                )
            )
            if status != "Pending":
                db.add(
                    ActivityLog(
                        task_id=task.id,
                        actor_id=users[assignee].id,
                        action="status",
                        detail=f"Updated task status to {status}",
                    )
                )
                db.add(
                    Comment(
                        task_id=task.id,
                        author_id=users[assignee].id,
                        body="Progress shared with the team. Ready for the next step.",
                    )
                )
        db.commit()
    print("Demo workspace created. See README for demo account credentials.")


if __name__ == "__main__":
    seed()
