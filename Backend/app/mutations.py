from fastapi import HTTPException

from .database import insert, transaction
from .models import now
from .security import passwords


def user_fields(data, role):
    return {
        "name": data.name,
        "email": str(data.email).lower(),
        "password_hash": passwords.hash(data.password),
        "role": role,
        "active": True,
        "created_at": now(),
    }


def write_as(db, user, operation):
    def write(session):
        current = db.users.find_one(
            {"_id": user["_id"], "active": True}, session=session
        )
        if not current or current["role"] != user["role"]:
            raise HTTPException(403, "Your permissions have changed")
        return operation(session)

    return transaction(db, write)


def delete_task_records(db, query, session):
    ids = db.tasks.distinct("_id", query, session=session)
    references = {"task_id": {"$in": ids}}
    db.comments.delete_many(references, session=session)
    db.activity_logs.delete_many(references, session=session)
    db.tasks.delete_many(query, session=session)


def record_activity(db, task_id, user, action, detail, session):
    insert(
        db,
        "activity_logs",
        {
            "task_id": task_id,
            "actor_id": user["_id"],
            "action": action,
            "detail": detail,
            "created_at": now(),
        },
        session,
    )
