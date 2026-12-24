import os
from collections.abc import Callable
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Request
from pymongo import IndexModel, MongoClient, ReturnDocument
from pymongo.database import Database
from pymongo.errors import OperationFailure
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

from .models import PHONE_PATTERN, PRIORITIES, PROJECT_STATUSES, ROLES, STATUSES

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

ID = {"bsonType": ["int", "long"], "minimum": 1}
TEXT = {"bsonType": "string"}
STAMP = {"bsonType": "date"}
DAY = {"bsonType": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}

FIELDS = {
    "users": {
        "name": {"bsonType": "string", "minLength": 2, "maxLength": 100},
        "email": {"bsonType": "string", "maxLength": 254, "pattern": "^[^@]+@[^@]+$"},
        "password_hash": TEXT,
        "role": {"enum": list(ROLES)},
        "active": {"bsonType": "bool"},
        "created_at": STAMP,
    },
    "projects": {
        "name": {"bsonType": "string", "minLength": 2, "maxLength": 150},
        "description": {"bsonType": "string", "maxLength": 5000},
        "manager_id": ID,
        "developer_ids": {
            "bsonType": "array",
            "items": ID,
            "maxItems": 100,
            "uniqueItems": True,
        },
        "start_date": DAY,
        "end_date": DAY,
        "status": {"enum": list(PROJECT_STATUSES)},
        "created_at": STAMP,
    },
    "tasks": {
        "title": {"bsonType": "string", "minLength": 2, "maxLength": 200},
        "description": {"bsonType": "string", "maxLength": 5000},
        "project_id": ID,
        "assignee_id": ID,
        "priority": {"enum": list(PRIORITIES)},
        "status": {"enum": list(STATUSES)},
        "start_date": DAY,
        "due_date": DAY,
        "created_at": STAMP,
        "updated_at": STAMP,
    },
    "comments": {
        "task_id": ID,
        "author_id": ID,
        "body": {"bsonType": "string", "minLength": 1, "maxLength": 3000},
        "created_at": STAMP,
    },
    "activity_logs": {
        "task_id": ID,
        "actor_id": ID,
        "action": {"bsonType": "string", "maxLength": 40},
        "detail": TEXT,
        "created_at": STAMP,
    },
}

INDEXES = {
    "users": [
        IndexModel("email", unique=True),
        IndexModel([("role", 1), ("name", 1), ("_id", 1)]),
    ],
    "projects": [
        IndexModel([("manager_id", 1), ("created_at", -1), ("_id", -1)]),
        IndexModel([("developer_ids", 1), ("created_at", -1), ("_id", -1)]),
        IndexModel([("created_at", -1), ("_id", -1)]),
    ],
    "tasks": [
        IndexModel([("project_id", 1), ("status", 1), ("due_date", 1)]),
        IndexModel([("assignee_id", 1), ("status", 1), ("due_date", 1)]),
        IndexModel([("due_date", 1), ("_id", 1)]),
        IndexModel([("updated_at", -1), ("_id", -1)]),
    ],
    "comments": [IndexModel([("task_id", 1), ("created_at", -1), ("_id", -1)])],
    "activity_logs": [IndexModel([("task_id", 1), ("created_at", -1), ("_id", -1)])],
}


def connect(uri=None, name=None):
    uri = uri or os.getenv("MONGODB_URI")
    if not uri:
        raise RuntimeError("Set MONGODB_URI in Backend/.env")
    client = MongoClient(
        uri, serverSelectionTimeoutMS=5000, timeoutMS=15000, tz_aware=True
    )
    return client[name or os.getenv("MONGODB_DATABASE", "taskflow")]


def initialize_database(db: Database):
    for name, fields in FIELDS.items():
        optional = (
            {"phone": {"bsonType": "string", "pattern": PHONE_PATTERN}}
            if name == "users"
            else {}
        )
        schema = {
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["_id", *fields],
                "additionalProperties": False,
                "properties": {"_id": ID, **fields, **optional},
            }
        }
        end = {"projects": "$end_date", "tasks": "$due_date"}.get(name)
        validator = (
            {"$and": [schema, {"$expr": {"$gte": [end, "$start_date"]}}]}
            if end
            else schema
        )
        try:
            db.create_collection(name, validator=validator, check_exists=False)
        except OperationFailure as error:
            if error.code != 48:
                raise
            db.command("collMod", name, validator=validator)
        db[name].create_indexes(INDEXES[name])
    db.counters.update_one(
        {"_id": "write_lock"}, {"$setOnInsert": {"value": 0}}, upsert=True
    )
    initialize_auth_storage(db)


def initialize_auth_storage(db: Database):
    required_fields = {
        "auth_sessions": {"user_id": ID, "expires_at": STAMP},
        "sign_in_emails": {
            "recipient": TEXT,
            "signed_in_at": STAMP,
            "available_at": STAMP,
            "expires_at": STAMP,
            "attempts": {"bsonType": ["int", "long"], "minimum": 0},
            "lease": TEXT,
        },
    }
    for name, fields in required_fields.items():
        validator = {
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["_id", *fields],
                "additionalProperties": False,
                "properties": {"_id": TEXT, **fields},
            }
        }
        try:
            db.create_collection(name, validator=validator, check_exists=False)
        except OperationFailure as error:
            if error.code != 48:
                raise
            db.command("collMod", name, validator=validator)
        db[name].create_index("expires_at", expireAfterSeconds=0)
    db.sign_in_emails.create_index("available_at")


def get_db(request: Request):
    return request.app.state.db


def transaction[T](db: Database, operation: Callable[..., T]) -> T:
    def run(session):
        # Serialize relationship changes before reading their transaction snapshot.
        db.counters.update_one(
            {"_id": "write_lock"}, {"$inc": {"value": 1}}, session=session
        )
        return operation(session)

    with db.client.start_session() as session:
        return session.with_transaction(
            run,
            read_concern=ReadConcern("snapshot"),
            write_concern=WriteConcern("majority"),
        )


def insert(db, collection, fields, session):
    counter = db.counters.find_one_and_update(
        {"_id": collection},
        {"$inc": {"value": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
        session=session,
    )
    document = {"_id": counter["value"], **fields}
    db[collection].insert_one(document, session=session)
    return document


def main():
    db = connect()
    try:
        initialize_database(db)
        print(f"Initialized MongoDB collections and indexes in {db.name}")
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
