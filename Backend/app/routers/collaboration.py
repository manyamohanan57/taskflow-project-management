from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from .. import schemas as s
from ..database import get_db, insert
from ..models import now
from ..mutations import record_activity, write_as
from ..queries import (
    output,
    paginate,
    task_or_404,
    users_by_id,
)
from ..security import (
    current_user,
    require_role,
)

router = APIRouter(prefix="/api")


@router.get(
    "/tasks/{task_id}/comments",
    response_model=s.Page[s.CommentOut],
    tags=["Collaboration"],
)
def list_comments(
    task_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_user),
    db: Database = Depends(get_db),
):
    task_or_404(db, user, task_id)
    rows, meta = paginate(
        db.comments,
        {"task_id": task_id},
        [("created_at", -1), ("_id", -1)],
        page,
        page_size,
    )
    names = users_by_id(db, [row["author_id"] for row in rows])
    return {
        "items": [
            output(row) | {"author_name": names[row["author_id"]]["name"]}
            for row in rows
        ],
        **meta,
    }


@router.post(
    "/tasks/{task_id}/comments",
    response_model=s.CommentOut,
    status_code=201,
    tags=["Collaboration"],
)
def add_comment(
    task_id: int,
    data: s.CommentInput,
    user: dict = Depends(require_role("manager", "developer")),
    db: Database = Depends(get_db),
):
    def create(session):
        task_or_404(db, user, task_id, session)
        comment = insert(
            db,
            "comments",
            {
                "task_id": task_id,
                "author_id": user["_id"],
                "body": data.body,
                "created_at": now(),
            },
            session,
        )
        record_activity(db, task_id, user, "comment", "Added a comment", session)
        return output(comment) | {"author_name": user["name"]}

    return write_as(db, user, create)


@router.get(
    "/tasks/{task_id}/activity",
    response_model=s.Page[s.ActivityOut],
    tags=["Collaboration"],
)
def list_activity(
    task_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_user),
    db: Database = Depends(get_db),
):
    task_or_404(db, user, task_id)
    rows, meta = paginate(
        db.activity_logs,
        {"task_id": task_id},
        [("created_at", -1), ("_id", -1)],
        page,
        page_size,
    )
    names = users_by_id(db, [row["actor_id"] for row in rows])
    return {
        "items": [
            output(row) | {"actor_name": names[row["actor_id"]]["name"]} for row in rows
        ],
        **meta,
    }
