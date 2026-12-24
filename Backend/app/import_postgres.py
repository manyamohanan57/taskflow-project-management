"""Import a PostgreSQL TaskFlow snapshot into an empty MongoDB database."""

import argparse
import json
import os
import subprocess
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import unquote, urlsplit

from dotenv import dotenv_values
from pymongo.errors import PyMongoError

from .database import FIELDS, connect, initialize_database, transaction
from .security import passwords

SOURCE_TABLES = (*FIELDS, "project_members")
DEMO_EMAILS = {
    f"demo.{name}@example.com"
    for name in ("admin", "manager", "developer", "taylor", "jamie")
}


def snapshot(psql, source_env):
    uri = dotenv_values(source_env).get("DATABASE_URL")
    if not uri:
        raise SystemExit("The source environment file must contain DATABASE_URL")
    source = urlsplit(uri)
    if source.scheme not in {"postgresql", "postgresql+psycopg2", "postgres"}:
        raise SystemExit("The source DATABASE_URL must point to PostgreSQL")
    items = ", ".join(
        f"'{table}', (SELECT coalesce(jsonb_agg(to_jsonb(row)), '[]'::jsonb) FROM {table} row)"
        for table in SOURCE_TABLES
    )
    sql = f"SELECT jsonb_build_object({items});"
    env = os.environ | {
        "PGPASSWORD": unquote(source.password or ""),
        "PGCLIENTENCODING": "UTF8",
    }
    command = [
        psql,
        "-X",
        "-Atq",
        "-w",
        "-v",
        "ON_ERROR_STOP=1",
        "-h",
        source.hostname or "localhost",
        "-p",
        str(source.port or 5432),
        "-U",
        unquote(source.username or ""),
        "-d",
        unquote(source.path.lstrip("/")),
        "-c",
        sql,
    ]
    result = subprocess.run(
        command,
        check=False,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    if result.returncode:
        raise SystemExit(
            "PostgreSQL snapshot failed. Verify psql, credentials, and the source schema."
        )
    return json.loads(result.stdout)


def normalize(source, rotate_demo_passwords):
    members = defaultdict(set)
    for record in source["project_members"]:
        members[record["project_id"]].add(record["user_id"])
    documents = {}
    credentials = {}
    for collection, fields in FIELDS.items():
        documents[collection] = []
        for record in source[collection]:
            document = {
                "_id": record["id"],
                **{field: record.get(field) for field in fields},
            }
            for field in ("created_at", "updated_at"):
                if field in document:
                    document[field] = datetime.fromisoformat(document[field])
            if collection == "projects":
                document["developer_ids"] = sorted(members[record["id"]])
            if collection == "users":
                document["email"] = document["email"].lower()
                email = document["email"]
                if email in DEMO_EMAILS and passwords.verify(
                    "TaskFlowDemo123!", document["password_hash"]
                ):
                    if not rotate_demo_passwords:
                        raise SystemExit(
                            "Known demo passwords found. Supply --credentials-out to rotate them before import."
                        )
                    replacement = token_urlsafe(24)
                    document["password_hash"] = passwords.hash(replacement)
                    credentials[email] = replacement
            documents[collection].append(document)
    return documents, credentials


def check_references(documents):
    users = {user["_id"]: user["role"] for user in documents["users"]}
    projects = {project["_id"]: project for project in documents["projects"]}
    task_ids = {task["_id"] for task in documents["tasks"]}
    for project in projects.values():
        if users.get(project["manager_id"]) != "manager" or any(
            users.get(member) != "developer" for member in project["developer_ids"]
        ):
            raise SystemExit("Source projects contain invalid user references")
    for task in documents["tasks"]:
        project = projects.get(task["project_id"])
        if not project or task["assignee_id"] not in project["developer_ids"]:
            raise SystemExit(
                "Source tasks contain invalid project or developer references"
            )
    for name, field in (("comments", "author_id"), ("activity_logs", "actor_id")):
        if any(
            row["task_id"] not in task_ids or row[field] not in users
            for row in documents[name]
        ):
            raise SystemExit(f"Source {name} contain invalid references")


def import_documents(db, documents):
    def write(session):
        for collection, rows in documents.items():
            if db[collection].count_documents({}, limit=1, session=session):
                raise SystemExit(
                    f"Destination is not empty ({collection}); no records were overwritten"
                )
            if rows:
                db[collection].insert_many(rows, session=session)
                db.counters.update_one(
                    {"_id": collection},
                    {"$max": {"value": max(row["_id"] for row in rows)}},
                    upsert=True,
                    session=session,
                )

    transaction(db, write)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-env", required=True, type=Path)
    parser.add_argument("--psql", default="psql")
    parser.add_argument(
        "--credentials-out",
        type=Path,
        help="New private file for rotated demo credentials",
    )
    args = parser.parse_args()
    documents, credentials = normalize(
        snapshot(args.psql, args.source_env), bool(args.credentials_out)
    )
    check_references(documents)
    db = connect()
    try:
        if any(db[name].count_documents({}, limit=1) for name in documents):
            raise SystemExit(
                "Destination already contains TaskFlow data; no records were overwritten"
            )
        initialize_database(db)
        if credentials:
            with args.credentials_out.open("x", encoding="utf-8") as file:
                json.dump(credentials, file, indent=2)
                file.write("\n")
        import_documents(db, documents)
        for name, rows in documents.items():
            actual = db[name].count_documents({})
            if actual != len(rows):
                raise SystemExit(
                    f"Verification count mismatch for {name}: expected {len(rows)}, found {actual}"
                )
            print(f"{name}: {actual}")
    except PyMongoError as error:
        raise SystemExit(
            f"MongoDB import failed ({type(error).__name__}, code {getattr(error, 'code', None)})"
        ) from None
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
