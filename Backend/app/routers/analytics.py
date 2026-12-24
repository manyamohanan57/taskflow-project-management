from fastapi import APIRouter, Depends
from pymongo.database import Database

from .. import schemas as s
from ..database import get_db
from ..models import PRIORITIES
from ..queries import (
    overdue_filter,
    project_scope,
    task_outputs,
    task_scope,
    users_by_id,
)
from ..security import (
    current_user,
)

router = APIRouter(prefix="/api")


@router.get("/dashboard", response_model=s.DashboardOut, tags=["Analytics"])
def dashboard(user: dict = Depends(current_user), db: Database = Depends(get_db)):
    scope = task_scope(db, user)
    facets = {
        "status": [{"$group": {"_id": "$status", "count": {"$sum": 1}}}],
        "priority": [{"$group": {"_id": "$priority", "count": {"$sum": 1}}}],
        "overdue": [{"$match": overdue_filter()}, {"$count": "count"}],
        "recent": [{"$sort": {"updated_at": -1, "_id": -1}}, {"$limit": 5}],
    }
    if user["role"] != "developer":
        facets["team"] = [
            {
                "$group": {
                    "_id": "$assignee_id",
                    "total": {"$sum": 1},
                    **{
                        key: {"$sum": {"$cond": [{"$eq": ["$status", status]}, 1, 0]}}
                        for key, status in {
                            "pending": "Pending",
                            "in_progress": "In Progress",
                            "in_review": "In Review",
                            "completed": "Completed",
                        }.items()
                    },
                    "overdue": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$and": [
                                        {
                                            "$lt": [
                                                "$due_date",
                                                overdue_filter()["due_date"]["$lt"],
                                            ]
                                        },
                                        {"$ne": ["$status", "Completed"]},
                                    ]
                                },
                                1,
                                0,
                            ]
                        }
                    },
                }
            }
        ]
    metrics = next(db.tasks.aggregate([{"$match": scope}, {"$facet": facets}]))
    statuses = {row["_id"]: row["count"] for row in metrics["status"]}
    priorities = {row["_id"]: row["count"] for row in metrics["priority"]}
    total = sum(statuses.values())
    completed = statuses.get("Completed", 0)
    team = metrics.get("team", [])
    people = users_by_id(db, [row["_id"] for row in team])
    user_counts = None
    if user["role"] == "admin":
        counts = {
            row["_id"]: row["count"]
            for row in db.users.aggregate(
                [{"$group": {"_id": "$role", "count": {"$sum": 1}}}]
            )
        }
        user_counts = {
            role: counts.get(role, 0) for role in ("admin", "manager", "developer")
        }
        user_counts["total"] = sum(user_counts.values())
    return {
        "total_projects": db.projects.count_documents(project_scope(user)),
        "total_tasks": total,
        "pending": statuses.get("Pending", 0),
        "in_progress": statuses.get("In Progress", 0),
        "in_review": statuses.get("In Review", 0),
        "completed": completed,
        "overdue": (metrics["overdue"] or [{"count": 0}])[0]["count"],
        "completion_percentage": round(100 * completed / total, 1) if total else 0,
        "priorities": {
            priority: priorities.get(priority, 0) for priority in PRIORITIES
        },
        "user_counts": user_counts,
        "team": sorted(
            (
                {
                    **row,
                    "id": row["_id"],
                    "name": people[row["_id"]]["name"],
                    "completion_percentage": round(
                        100 * row["completed"] / row["total"], 1
                    ),
                }
                for row in team
                if row["_id"] in people
            ),
            key=lambda row: row["name"],
        ),
        "recent_tasks": task_outputs(db, metrics["recent"]),
    }
