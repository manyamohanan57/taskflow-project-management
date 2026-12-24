from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.database import Database

from .. import schemas as s
from ..database import get_db, insert
from ..mutations import user_fields, write_as
from ..queries import (
    output,
    paginate,
    search_term,
)
from ..security import (
    require_role,
)

router = APIRouter(prefix="/api")


@router.get("/users", response_model=s.Page[s.UserOut], tags=["Users"])
def list_users(
    search: str = "",
    role: s.Role | None = None,
    active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _user: dict = Depends(require_role("admin")),
    db: Database = Depends(get_db),
):
    query = {}
    if search:
        query["$or"] = [{"name": search_term(search)}, {"email": search_term(search)}]
    if role:
        query["role"] = role
    if active is not None:
        query["active"] = active
    rows, meta = paginate(db.users, query, [("name", 1), ("_id", 1)], page, page_size)
    return {"items": [output(row, "password_hash") for row in rows], **meta}


@router.post("/users", response_model=s.UserOut, status_code=201, tags=["Users"])
def create_user(
    data: s.UserCreate,
    admin: dict = Depends(require_role("admin")),
    db: Database = Depends(get_db),
):
    fields = user_fields(data, data.role)
    return output(
        write_as(db, admin, lambda session: insert(db, "users", fields, session)),
        "password_hash",
    )


@router.patch("/users/{user_id}", response_model=s.UserOut, tags=["Users"])
def update_user(
    user_id: int,
    data: s.UserUpdate,
    admin: dict = Depends(require_role("admin")),
    db: Database = Depends(get_db),
):
    def update(session):
        user = db.users.find_one({"_id": user_id}, session=session)
        if user is None:
            raise HTTPException(404, "User not found")
        if user_id == admin["_id"] and (not data.active or data.role != "admin"):
            raise HTTPException(
                400, "You cannot disable or demote your own administrator account"
            )
        if data.role != user["role"] or not data.active:
            assignments = {"$or": [{"manager_id": user_id}, {"developer_ids": user_id}]}
            if db.projects.find_one(assignments, {"_id": 1}, session=session):
                raise HTTPException(
                    409,
                    "Remove project assignments before changing this user's role or access",
                )
        fields = data.model_dump()
        db.users.update_one({"_id": user_id}, {"$set": fields}, session=session)
        return output(user | fields, "password_hash")

    return write_as(db, admin, update)
