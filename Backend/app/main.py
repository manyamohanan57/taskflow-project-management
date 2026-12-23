import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from . import schemas as s
from .database import SessionLocal, get_db, migrate_database
from .models import (
    ActivityLog,
    Comment,
    PRIORITIES,
    Project,
    ProjectMember,
    Task,
    User,
    now,
)
from .queries import (
    describe_task,
    overdue_filter,
    paginate,
    project_or_404,
    project_outputs,
    project_query,
    project_scope,
    task_or_404,
    task_output,
    task_query,
    task_scope,
)
from .security import (
    COOKIE_NAME,
    TOKEN_MINUTES,
    current_user,
    issue_token,
    passwords,
    require_role,
    secret,
)


@asynccontextmanager
async def lifespan(_app):
    secret()
    migrate_database()
    with SessionLocal() as db:
        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")
        if (
            email
            and password
            and not db.scalar(select(User).where(User.role == "admin"))
        ):
            if len(password) < 8 or password.startswith("replace-with-"):
                raise RuntimeError(
                    "ADMIN_PASSWORD must contain at least eight characters"
                )
            db.add(
                User(
                    name="Workspace Admin",
                    email=email,
                    password_hash=passwords.hash(password),
                    role="admin",
                )
            )
            db.commit()
    yield


app = FastAPI(
    title="TaskFlow API",
    description="Project and Team Management System",
    version="1.0.0",
    lifespan=lifespan,
)
origins = os.getenv(
    "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def validate_browser_origin(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.headers.get(
        "origin"
    ):
        origin = request.headers["origin"]
        if origin not in origins and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Untrusted request origin"}, status_code=403)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error(_request, exc):
    errors = [
        {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
        for error in exc.errors()
    ]
    return JSONResponse(
        {"detail": "Please check the fields", "errors": errors}, status_code=422
    )


@app.exception_handler(IntegrityError)
async def conflict_error(_request, _exc):
    return JSONResponse(
        {"detail": "This update conflicts with existing records"}, status_code=409
    )


@app.exception_handler(SQLAlchemyError)
async def database_error(_request, exc):
    logging.getLogger(__name__).error("Database request failed: %s", type(exc).__name__)
    return JSONResponse(
        {"detail": "Database temporarily unavailable. Please retry."}, status_code=503
    )


@app.get("/")
def root():
    return {"message": "TaskFlow API is running"}


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "healthy"}


def new_user(db, data, role):
    email = str(data.email).lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(
        name=data.name,
        email=email,
        password_hash=passwords.hash(data.password),
        role=role,
    )
    db.add(user)
    db.commit()
    return user


@app.post(
    "/api/auth/register",
    response_model=s.UserOut,
    status_code=201,
    tags=["Authentication"],
)
def register(data: s.Registration, db: Session = Depends(get_db)):
    return new_user(db, data, "developer")


@app.post("/api/auth/login", response_model=s.LoginOut, tags=["Authentication"])
def login(data: s.Login, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == str(data.email).lower()))
    if (
        not user
        or not user.active
        or not passwords.verify(data.password, user.password_hash)
    ):
        raise HTTPException(401, "Invalid email or password")
    token = issue_token(user.id)
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="strict",
        max_age=TOKEN_MINUTES * 60,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": s.UserOut.model_validate(user),
    }


@app.post("/api/auth/logout", tags=["Authentication"])
def logout(response: Response):
    response.delete_cookie(
        COOKIE_NAME,
        samesite="strict",
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        httponly=True,
    )
    return {"message": "Signed out"}


@app.get("/api/auth/me", response_model=s.UserOut, tags=["Authentication"])
def me(user: User = Depends(current_user)):
    return user


@app.patch("/api/auth/me", response_model=s.UserOut, tags=["Authentication"])
def update_profile(
    data: s.ProfileUpdate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    user.name = data.name
    db.commit()
    return user


@app.get("/api/users", response_model=s.Page[s.UserOut], tags=["Users"])
def list_users(
    search: str = "",
    role: s.Role | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    query = select(User).where(
        User.name.ilike(f"%{search}%") | User.email.ilike(f"%{search}%")
    )
    if role:
        query = query.where(User.role == role)
    rows, meta = paginate(db, query.order_by(User.name, User.id), page, page_size)
    return {"items": [row[0] for row in rows], **meta}


@app.post("/api/users", response_model=s.UserOut, status_code=201, tags=["Users"])
def create_user(
    data: s.UserCreate,
    _user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    return new_user(db, data, data.role)


@app.patch("/api/users/{user_id}", response_model=s.UserOut, tags=["Users"])
def update_user(
    user_id: int,
    data: s.UserUpdate,
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.id == admin.id and (not data.active or data.role != "admin"):
        raise HTTPException(
            400, "You cannot disable or demote your own administrator account"
        )
    if data.role != user.role or not data.active:
        manages = db.scalar(
            select(Project.id).where(Project.manager_id == user_id).limit(1)
        )
        member = db.scalar(
            select(ProjectMember.project_id)
            .where(ProjectMember.user_id == user_id)
            .limit(1)
        )
        if manages or member:
            raise HTTPException(
                409,
                "Remove project assignments before changing this user's role or access",
            )
    for key, value in data.model_dump().items():
        setattr(user, key, value)
    db.commit()
    return user


def validate_members(db, data):
    manager = db.get(User, data.manager_id)
    ids = set(data.developer_ids)
    developers = db.scalars(
        select(User).where(
            User.id.in_(ids), User.role == "developer", User.active.is_(True)
        )
    ).all()
    if not manager or manager.role != "manager" or not manager.active:
        raise HTTPException(422, "Select an active project manager")
    if len(developers) != len(ids):
        raise HTTPException(422, "Select active developers only")
    return ids


@app.get("/api/projects", response_model=s.Page[s.ProjectOut], tags=["Projects"])
def list_projects(
    search: str = "",
    status: s.ProjectStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = project_query(user).where(
        project_scope(user), Project.name.ilike(f"%{search}%")
    )
    if status:
        query = query.where(Project.status == status)
    rows, meta = paginate(
        db,
        query.order_by(Project.created_at.desc(), Project.id.desc()),
        page,
        page_size,
    )
    return {"items": project_outputs(db, rows), **meta}


@app.get("/api/projects/{project_id}", response_model=s.ProjectOut, tags=["Projects"])
def get_project(
    project_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    project_or_404(db, user, project_id)
    return project_outputs(
        db, db.execute(project_query(user).where(Project.id == project_id)).all()
    )[0]


@app.post(
    "/api/projects", response_model=s.ProjectOut, status_code=201, tags=["Projects"]
)
def create_project(
    data: s.ProjectInput,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    ids = validate_members(db, data)
    project = Project(**data.model_dump(exclude={"developer_ids"}))
    db.add(project)
    db.flush()
    db.add_all([ProjectMember(project_id=project.id, user_id=id) for id in ids])
    db.commit()
    return get_project(project.id, user, db)


@app.put("/api/projects/{project_id}", response_model=s.ProjectOut, tags=["Projects"])
def update_project(
    project_id: int,
    data: s.ProjectInput,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    project = project_or_404(db, user, project_id, lock=True)
    ids = validate_members(db, data)
    assigned = set(
        db.scalars(select(Task.assignee_id).where(Task.project_id == project_id)).all()
    )
    if not assigned.issubset(ids):
        raise HTTPException(
            409, "Reassign tasks before removing their developers from this project"
        )
    for key, value in data.model_dump(exclude={"developer_ids"}).items():
        setattr(project, key, value)
    db.execute(delete(ProjectMember).where(ProjectMember.project_id == project_id))
    db.add_all([ProjectMember(project_id=project_id, user_id=id) for id in ids])
    db.commit()
    return get_project(project_id, user, db)


@app.delete("/api/projects/{project_id}", status_code=204, tags=["Projects"])
def delete_project(
    project_id: int,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    db.delete(project_or_404(db, user, project_id))
    db.commit()
    return Response(status_code=204)


def validate_task(db, user, data):
    project_or_404(db, user, data.project_id, lock=True)
    member = db.get(ProjectMember, (data.project_id, data.assignee_id))
    developer = db.get(User, data.assignee_id)
    if (
        not member
        or not developer
        or not developer.active
        or developer.role != "developer"
    ):
        raise HTTPException(422, "Assignee must be an active developer on this project")


def log_activity(db, task, user, action, detail):
    db.add(ActivityLog(task_id=task.id, actor_id=user.id, action=action, detail=detail))


@app.get("/api/tasks", response_model=s.Page[s.TaskOut], tags=["Tasks"])
def list_tasks(
    search: str = "",
    status: s.TaskStatus | None = None,
    priority: s.Priority | None = None,
    project_id: int | None = None,
    overdue: bool = False,
    sort: str = Query("due_asc", pattern="^(due_asc|due_desc|recent)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = task_query().where(task_scope(user), Task.title.ilike(f"%{search}%"))
    if status:
        query = query.where(Task.status == status)
    if priority:
        query = query.where(Task.priority == priority)
    if project_id:
        query = query.where(Task.project_id == project_id)
    if overdue:
        query = query.where(overdue_filter())
    ordering = {
        "due_asc": Task.due_date.asc(),
        "due_desc": Task.due_date.desc(),
        "recent": Task.updated_at.desc(),
    }
    rows, meta = paginate(db, query.order_by(ordering[sort], Task.id), page, page_size)
    return {"items": [task_output(row) for row in rows], **meta}


@app.get("/api/tasks/{task_id}", response_model=s.TaskOut, tags=["Tasks"])
def get_task(
    task_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    task_or_404(db, user, task_id)
    return describe_task(db, task_id)


@app.post("/api/tasks", response_model=s.TaskOut, status_code=201, tags=["Tasks"])
def create_task(
    data: s.TaskInput,
    user: User = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    validate_task(db, user, data)
    task = Task(**data.model_dump())
    db.add(task)
    db.flush()
    log_activity(
        db,
        task,
        user,
        "created",
        f"Task created and assigned to {db.get(User, task.assignee_id).name}",
    )
    db.commit()
    return describe_task(db, task.id)


@app.put("/api/tasks/{task_id}", response_model=s.TaskOut, tags=["Tasks"])
def update_task(
    task_id: int,
    data: s.TaskInput,
    user: User = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    task = task_or_404(db, user, task_id, lock=True)
    validate_task(db, user, data)
    if task.assignee_id != data.assignee_id:
        old_name = db.get(User, task.assignee_id).name
        new_name = db.get(User, data.assignee_id).name
        log_activity(
            db, task, user, "assignment", f"Reassigned from {old_name} to {new_name}"
        )
    for key, value in data.model_dump().items():
        setattr(task, key, value)
    task.updated_at = now()
    db.commit()
    return describe_task(db, task_id)


@app.delete("/api/tasks/{task_id}", status_code=204, tags=["Tasks"])
def delete_task(
    task_id: int,
    user: User = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    db.delete(task_or_404(db, user, task_id))
    db.commit()
    return Response(status_code=204)


@app.patch("/api/tasks/{task_id}/status", response_model=s.TaskOut, tags=["Tasks"])
def change_status(
    task_id: int,
    data: s.StatusUpdate,
    user: User = Depends(require_role("developer", "manager")),
    db: Session = Depends(get_db),
):
    task = task_or_404(db, user, task_id, lock=True)
    allowed = (
        {
            "Pending": ["In Progress"],
            "In Progress": ["Pending", "In Review"],
            "In Review": [],
            "Completed": [],
        }
        if user.role == "developer"
        else {
            "Pending": [],
            "In Progress": [],
            "In Review": ["In Progress", "Completed"],
            "Completed": ["In Progress"],
        }
    )
    if data.status == task.status:
        return describe_task(db, task_id)
    if data.status not in allowed[task.status]:
        raise HTTPException(
            422, "This status transition is not available for your role"
        )
    log_activity(db, task, user, "status", f"{task.status} → {data.status}")
    task.status = data.status
    task.updated_at = now()
    db.commit()
    return describe_task(db, task_id)


@app.get(
    "/api/tasks/{task_id}/comments",
    response_model=s.Page[s.CommentOut],
    tags=["Collaboration"],
)
def list_comments(
    task_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    task_or_404(db, user, task_id)
    query = (
        select(Comment, User.name)
        .join(User, User.id == Comment.author_id)
        .where(Comment.task_id == task_id)
        .order_by(Comment.created_at.desc(), Comment.id.desc())
    )
    rows, meta = paginate(db, query, page, page_size)
    return {
        "items": [
            {
                "id": item.id,
                "author_id": item.author_id,
                "author_name": name,
                "body": item.body,
                "created_at": item.created_at,
            }
            for item, name in rows
        ],
        **meta,
    }


@app.post(
    "/api/tasks/{task_id}/comments",
    response_model=s.CommentOut,
    status_code=201,
    tags=["Collaboration"],
)
def add_comment(
    task_id: int,
    data: s.CommentInput,
    user: User = Depends(require_role("manager", "developer")),
    db: Session = Depends(get_db),
):
    task = task_or_404(db, user, task_id)
    item = Comment(task_id=task.id, author_id=user.id, body=data.body)
    db.add(item)
    log_activity(db, task, user, "comment", "Added a comment")
    db.commit()
    return {
        "id": item.id,
        "author_id": user.id,
        "author_name": user.name,
        "body": item.body,
        "created_at": item.created_at,
    }


@app.get(
    "/api/tasks/{task_id}/activity",
    response_model=s.Page[s.ActivityOut],
    tags=["Collaboration"],
)
def list_activity(
    task_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    task_or_404(db, user, task_id)
    query = (
        select(ActivityLog, User.name)
        .join(User, User.id == ActivityLog.actor_id)
        .where(ActivityLog.task_id == task_id)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    )
    rows, meta = paginate(db, query, page, page_size)
    return {
        "items": [
            {
                "id": item.id,
                "actor_name": name,
                "action": item.action,
                "detail": item.detail,
                "created_at": item.created_at,
            }
            for item, name in rows
        ],
        **meta,
    }


@app.get("/api/dashboard", response_model=s.DashboardOut, tags=["Analytics"])
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    scope = task_scope(user)
    project_total = db.scalar(select(func.count(Project.id)).where(project_scope(user)))
    statuses = dict(
        db.execute(
            select(Task.status, func.count()).where(scope).group_by(Task.status)
        ).all()
    )
    priorities = dict(
        db.execute(
            select(Task.priority, func.count()).where(scope).group_by(Task.priority)
        ).all()
    )
    total = sum(statuses.values())
    completed = statuses.get("Completed", 0)
    team = []
    if user.role != "developer":
        team = [
            {"name": name, "total": count, "completed": done}
            for name, count, done in db.execute(
                select(
                    User.name,
                    func.count(Task.id),
                    func.count(Task.id).filter(Task.status == "Completed"),
                )
                .join(Task, Task.assignee_id == User.id)
                .where(scope)
                .group_by(User.id, User.name)
                .order_by(User.name)
            )
        ]
    return {
        "total_projects": project_total,
        "total_tasks": total,
        "pending": statuses.get("Pending", 0),
        "in_progress": statuses.get("In Progress", 0),
        "in_review": statuses.get("In Review", 0),
        "completed": completed,
        "overdue": db.scalar(
            select(func.count(Task.id)).where(scope, overdue_filter())
        ),
        "completion_percentage": round(100 * completed / total, 1) if total else 0,
        "priorities": {p: priorities.get(p, 0) for p in PRIORITIES},
        "team": team,
        "recent_tasks": [
            task_output(row)
            for row in db.execute(
                task_query()
                .where(scope)
                .order_by(Task.updated_at.desc(), Task.id.desc())
                .limit(5)
            )
        ],
    }
