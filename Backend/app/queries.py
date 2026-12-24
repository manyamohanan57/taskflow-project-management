import re
from datetime import date

from fastapi import HTTPException


def output(document, *excluded):
    return {"id": document["_id"]} | {
        key: value for key, value in document.items() if key not in ("_id", *excluded)
    }


def project_scope(user):
    if user["role"] == "admin":
        return {}
    if user["role"] == "manager":
        return {"manager_id": user["_id"]}
    return {"developer_ids": user["_id"]}


def task_scope(db, user, session=None):
    if user["role"] == "admin":
        return {}
    if user["role"] == "manager":
        ids = db.projects.distinct("_id", project_scope(user), session=session)
        return {"project_id": {"$in": ids}}
    return {"assignee_id": user["_id"]}


def project_or_404(db, user, project_id, session=None):
    project = db.projects.find_one(
        {"_id": project_id, **project_scope(user)}, session=session
    )
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


def task_or_404(db, user, task_id, session=None):
    task = db.tasks.find_one(
        {"_id": task_id, **task_scope(db, user, session)}, session=session
    )
    if task is None:
        raise HTTPException(404, "Task not found")
    return task


def overdue_filter():
    return {
        "due_date": {"$lt": date.today().isoformat()},
        "status": {"$ne": "Completed"},
    }


def search_term(value):
    return {"$regex": re.escape(value), "$options": "i"}


def paginate(collection, query, sort, page, page_size):
    rows = list(
        collection.find(query).sort(sort).skip((page - 1) * page_size).limit(page_size)
    )
    return rows, {
        "total": collection.count_documents(query),
        "page": page,
        "page_size": page_size,
    }


def users_by_id(db, ids, session=None):
    return {
        user["_id"]: user
        for user in db.users.find({"_id": {"$in": list(set(ids))}}, session=session)
    }


def task_outputs(db, tasks, session=None):
    if not tasks:
        return []
    projects = {
        project["_id"]: project["name"]
        for project in db.projects.find(
            {"_id": {"$in": list({task["project_id"] for task in tasks})}},
            {"name": 1},
            session=session,
        )
    }
    users = users_by_id(db, [task["assignee_id"] for task in tasks], session)
    today = date.today().isoformat()
    return [
        output(task)
        | {
            "project_name": projects.get(task["project_id"], ""),
            "assignee_name": users.get(task["assignee_id"], {}).get("name", ""),
            "overdue": task["due_date"] < today and task["status"] != "Completed",
        }
        for task in tasks
    ]


def project_outputs(db, user, projects, session=None):
    if not projects:
        return []
    ids = [project["_id"] for project in projects]
    people = users_by_id(
        db,
        [
            person_id
            for project in projects
            for person_id in [project["manager_id"], *project["developer_ids"]]
        ],
        session,
    )
    scope = task_scope(db, user, session)
    counts = {
        row["_id"]: row
        for row in db.tasks.aggregate(
            [
                {"$match": {"$and": [scope, {"project_id": {"$in": ids}}]}},
                {
                    "$group": {
                        "_id": "$project_id",
                        "total": {"$sum": 1},
                        "completed": {
                            "$sum": {"$cond": [{"$eq": ["$status", "Completed"]}, 1, 0]}
                        },
                    }
                },
            ],
            session=session,
        )
    }
    return [
        output(project)
        | {
            "manager_name": people.get(project["manager_id"], {}).get("name", ""),
            "developers": sorted(
                (
                    output(people[member], "password_hash")
                    for member in project["developer_ids"]
                    if member in people
                ),
                key=lambda member: (member["name"], member["id"]),
            ),
            "total_tasks": counts.get(project["_id"], {}).get("total", 0),
            "completed_tasks": counts.get(project["_id"], {}).get("completed", 0),
        }
        for project in projects
    ]
