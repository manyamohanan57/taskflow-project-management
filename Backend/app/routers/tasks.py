from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pymongo.database import Database

from .. import schemas as s
from ..database import get_db, insert
from ..models import now
from ..mutations import delete_task_records, record_activity, write_as
from ..queries import (
    overdue_filter,
    paginate,
    project_or_404,
    search_term,
    task_or_404,
    task_outputs,
    task_scope,
)
from ..security import (
    current_user,
    require_role,
)

router = APIRouter(prefix="/api")


@router.get("/tasks", response_model=s.Page[s.TaskOut], tags=["Tasks"])
def list_tasks(
    search: str = "",
    status: s.TaskStatus | None = None,
    priority: s.Priority | None = None,
    project_id: int | None = None,
    assignee_id: int | None = Query(None, gt=0),
    overdue: bool = False,
    sort: str = Query("due_asc", pattern="^(due_asc|due_desc|recent)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_user),
    db: Database = Depends(get_db),
):
    filters = [task_scope(db, user)]
    if search:
        filters.append({"title": search_term(search)})
    if status:
        filters.append({"status": status})
    if priority:
        filters.append({"priority": priority})
    if project_id:
        filters.append({"project_id": project_id})
    if assignee_id is not None:
        filters.append({"assignee_id": assignee_id})
    if overdue:
        filters.append(overdue_filter())
    order = {
        "due_asc": ("due_date", 1),
        "due_desc": ("due_date", -1),
        "recent": ("updated_at", -1),
    }
    rows, meta = paginate(
        db.tasks, {"$and": filters}, [order[sort], ("_id", 1)], page, page_size
    )
    return {"items": task_outputs(db, rows), **meta}


@router.get("/tasks/{task_id}", response_model=s.TaskOut, tags=["Tasks"])
def get_task(
    task_id: int, user: dict = Depends(current_user), db: Database = Depends(get_db)
):
    return task_outputs(db, [task_or_404(db, user, task_id)])[0]


def validate_assignment(db, user, data, session):
    project = project_or_404(db, user, data.project_id, session)
    developer = db.users.find_one(
        {
            "_id": data.assignee_id,
            "active": True,
            "role": "developer",
        },
        session=session,
    )
    if developer is None or data.assignee_id not in project["developer_ids"]:
        raise HTTPException(422, "Assignee must be an active developer on this project")
    return developer


@router.post("/tasks", response_model=s.TaskOut, status_code=201, tags=["Tasks"])
def create_task(
    data: s.TaskInput,
    user: dict = Depends(require_role("manager")),
    db: Database = Depends(get_db),
):
    def create(session):
        developer = validate_assignment(db, user, data, session)
        timestamp = now()
        task = insert(
            db,
            "tasks",
            data.model_dump(mode="json")
            | {
                "status": "Pending",
                "created_at": timestamp,
                "updated_at": timestamp,
            },
            session,
        )
        record_activity(
            db,
            task["_id"],
            user,
            "created",
            f"Task created and assigned to {developer['name']}",
            session,
        )
        return task_outputs(db, [task], session)[0]

    return write_as(db, user, create)


@router.put("/tasks/{task_id}", response_model=s.TaskOut, tags=["Tasks"])
def update_task(
    task_id: int,
    data: s.TaskInput,
    user: dict = Depends(require_role("manager")),
    db: Database = Depends(get_db),
):
    def update(session):
        task = task_or_404(db, user, task_id, session)
        developer = validate_assignment(db, user, data, session)
        if task["assignee_id"] != data.assignee_id:
            old = db.users.find_one({"_id": task["assignee_id"]}, session=session)
            record_activity(
                db,
                task_id,
                user,
                "assignment",
                f"Reassigned from {old['name']} to {developer['name']}",
                session,
            )
        fields = data.model_dump(mode="json") | {"updated_at": now()}
        db.tasks.update_one({"_id": task_id}, {"$set": fields}, session=session)
        return task_outputs(db, [task | fields], session)[0]

    return write_as(db, user, update)


@router.delete("/tasks/{task_id}", status_code=204, tags=["Tasks"])
def delete_task(
    task_id: int,
    user: dict = Depends(require_role("manager")),
    db: Database = Depends(get_db),
):
    def delete(session):
        task_or_404(db, user, task_id, session)
        delete_task_records(db, {"_id": task_id}, session)

    write_as(db, user, delete)
    return Response(status_code=204)


@router.patch("/tasks/{task_id}/status", response_model=s.TaskOut, tags=["Tasks"])
def change_status(
    task_id: int,
    data: s.StatusUpdate,
    user: dict = Depends(require_role("developer", "manager")),
    db: Database = Depends(get_db),
):
    transitions = {
        "developer": {
            "Pending": ["In Progress"],
            "In Progress": ["Pending", "In Review"],
        },
        "manager": {
            "In Review": ["In Progress", "Completed"],
            "Completed": ["In Progress"],
        },
    }

    def update(session):
        task = task_or_404(db, user, task_id, session)
        if data.status == task["status"]:
            return task_outputs(db, [task], session)[0]
        if data.status not in transitions[user["role"]].get(task["status"], []):
            raise HTTPException(
                422, "This status transition is not available for your role"
            )
        record_activity(
            db, task_id, user, "status", f"{task['status']} → {data.status}", session
        )
        fields = {"status": data.status, "updated_at": now()}
        db.tasks.update_one({"_id": task_id}, {"$set": fields}, session=session)
        return task_outputs(db, [task | fields], session)[0]

    return write_as(db, user, update)
