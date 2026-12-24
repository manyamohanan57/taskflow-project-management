from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pymongo.database import Database

from .. import schemas as s
from ..database import get_db, insert
from ..models import now
from ..mutations import delete_task_records, write_as
from ..queries import (
    paginate,
    project_or_404,
    project_outputs,
    project_scope,
    search_term,
    users_by_id,
)
from ..security import (
    current_user,
    require_role,
)

router = APIRouter(prefix="/api")


def project_fields(db, data, session):
    developer_ids = sorted(set(data.developer_ids))
    people = users_by_id(db, [data.manager_id, *developer_ids], session)
    manager = people.get(data.manager_id)
    if not manager or manager["role"] != "manager" or not manager["active"]:
        raise HTTPException(422, "Select an active project manager")
    if any(
        id not in people
        or people[id]["role"] != "developer"
        or not people[id]["active"]
        for id in developer_ids
    ):
        raise HTTPException(422, "Select active developers only")
    return data.model_dump(mode="json") | {"developer_ids": developer_ids}


@router.get("/projects", response_model=s.Page[s.ProjectOut], tags=["Projects"])
def list_projects(
    search: str = "",
    status: s.ProjectStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_user),
    db: Database = Depends(get_db),
):
    query = project_scope(user)
    if search:
        query["name"] = search_term(search)
    if status:
        query["status"] = status
    rows, meta = paginate(
        db.projects, query, [("created_at", -1), ("_id", -1)], page, page_size
    )
    return {"items": project_outputs(db, user, rows), **meta}


@router.get("/projects/{project_id}", response_model=s.ProjectOut, tags=["Projects"])
def get_project(
    project_id: int, user: dict = Depends(current_user), db: Database = Depends(get_db)
):
    return project_outputs(db, user, [project_or_404(db, user, project_id)])[0]


@router.post(
    "/projects", response_model=s.ProjectOut, status_code=201, tags=["Projects"]
)
def create_project(
    data: s.ProjectInput,
    user: dict = Depends(require_role("admin")),
    db: Database = Depends(get_db),
):
    def create(session):
        fields = project_fields(db, data, session) | {"created_at": now()}
        project = insert(db, "projects", fields, session)
        return project_outputs(db, user, [project], session)[0]

    return write_as(db, user, create)


@router.put("/projects/{project_id}", response_model=s.ProjectOut, tags=["Projects"])
def update_project(
    project_id: int,
    data: s.ProjectInput,
    user: dict = Depends(require_role("admin")),
    db: Database = Depends(get_db),
):
    def update(session):
        project = project_or_404(db, user, project_id, session)
        fields = project_fields(db, data, session)
        assigned = db.tasks.find_one(
            {
                "project_id": project_id,
                "assignee_id": {"$nin": fields["developer_ids"]},
            },
            {"_id": 1},
            session=session,
        )
        if assigned:
            raise HTTPException(
                409, "Reassign tasks before removing their developers from this project"
            )
        db.projects.update_one({"_id": project_id}, {"$set": fields}, session=session)
        return project_outputs(db, user, [project | fields], session)[0]

    return write_as(db, user, update)


@router.delete("/projects/{project_id}", status_code=204, tags=["Projects"])
def delete_project(
    project_id: int,
    user: dict = Depends(require_role("admin")),
    db: Database = Depends(get_db),
):
    def delete(session):
        project_or_404(db, user, project_id, session)
        delete_task_records(db, {"project_id": project_id}, session)
        db.projects.delete_one({"_id": project_id}, session=session)

    write_as(db, user, delete)
    return Response(status_code=204)
