from datetime import date

from fastapi import HTTPException
from sqlalchemy import and_, func, select

from .models import Project, ProjectMember, Task, User


def project_scope(user):
    if user.role == "admin":
        return True
    if user.role == "manager":
        return Project.manager_id == user.id
    return Project.id.in_(
        select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    )


def task_scope(user):
    if user.role == "admin":
        return True
    if user.role == "manager":
        return Task.project_id.in_(
            select(Project.id).where(Project.manager_id == user.id)
        )
    return Task.assignee_id == user.id


def project_or_404(db, user, project_id, lock=False):
    query = select(Project).where(Project.id == project_id, project_scope(user))
    project = db.scalar(query.with_for_update() if lock else query)
    if not project:
        raise HTTPException(404, "Project not found")
    return project


def task_or_404(db, user, task_id, lock=False):
    query = select(Task).where(Task.id == task_id, task_scope(user))
    task = db.scalar(query.with_for_update() if lock else query)
    if not task:
        raise HTTPException(404, "Task not found")
    return task


def overdue_filter():
    return and_(Task.due_date < date.today(), Task.status != "Completed")


def paginate(db, query, page, page_size):
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.execute(query.offset((page - 1) * page_size).limit(page_size)).all()
    return rows, {"total": total, "page": page, "page_size": page_size}


def task_query():
    return (
        select(Task, Project.name, User.name)
        .join(Project, Project.id == Task.project_id)
        .join(User, User.id == Task.assignee_id)
    )


def task_output(row):
    task, project_name, assignee_name = row
    return {
        column.name: getattr(task, column.name) for column in Task.__table__.columns
    } | {
        "project_name": project_name,
        "assignee_name": assignee_name,
        "overdue": task.due_date < date.today() and task.status != "Completed",
    }


def describe_task(db, task_id):
    return task_output(db.execute(task_query().where(Task.id == task_id)).one())


def project_query(user):
    counts = (
        select(
            Task.project_id,
            func.count().label("total"),
            func.count().filter(Task.status == "Completed").label("completed"),
        )
        .where(task_scope(user))
        .group_by(Task.project_id)
        .subquery()
    )
    return (
        select(
            Project,
            User.name,
            func.coalesce(counts.c.total, 0),
            func.coalesce(counts.c.completed, 0),
        )
        .join(User, User.id == Project.manager_id)
        .outerjoin(counts, counts.c.project_id == Project.id)
    )


def project_outputs(db, rows):
    ids = [row[0].id for row in rows]
    members = {project_id: [] for project_id in ids}
    if ids:
        for project_id, user in db.execute(
            select(ProjectMember.project_id, User)
            .join(User, User.id == ProjectMember.user_id)
            .where(ProjectMember.project_id.in_(ids))
            .order_by(User.name)
        ):
            members[project_id].append(user)
    return [
        {
            column.name: getattr(project, column.name)
            for column in Project.__table__.columns
        }
        | {
            "manager_name": manager_name,
            "developer_ids": [user.id for user in members[project.id]],
            "developers": members[project.id],
            "total_tasks": total,
            "completed_tasks": completed,
        }
        for project, manager_name, total, completed in rows
    ]
