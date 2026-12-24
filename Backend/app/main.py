import logging
import os
from asyncio import to_thread
from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from . import schemas as s
from .database import connect, get_db, insert, transaction
from .email_delivery import SMTPSettings, run_mail_worker
from .mutations import user_fields
from .routers import analytics, auth, collaboration, projects, tasks, users
from .security import RateLimiter, rate_limit_settings, validate_security_settings


@asynccontextmanager
async def lifespan(app):
    validate_security_settings()
    smtp = SMTPSettings.from_env()
    db = connect()
    worker = None
    stop = Event()
    try:
        db.command("ping")
        if db.counters.find_one({"_id": "write_lock"}) is None:
            raise RuntimeError(
                "Initialize MongoDB with python -m app.database before starting TaskFlow"
            )
        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")
        if email and password and not db.users.find_one({"role": "admin"}):
            data = s.UserCreate(
                name="Workspace Admin", email=email, password=password, role="admin"
            )
            transaction(db, lambda session: bootstrap_admin(db, data, session))
        storage = {"auth_sessions", "sign_in_emails"}
        if not storage.issubset(db.list_collection_names()):
            raise RuntimeError(
                "Provision authentication storage with python -m app.database"
            )
        app.state.db = db
        app.state.sign_in_mail_enabled = smtp is not None
        if smtp is not None:
            worker = Thread(
                target=run_mail_worker,
                args=(db, smtp, stop),
                name="taskflow-mail",
                daemon=True,
            )
            worker.start()
        yield
    finally:
        if worker is not None:
            stop.set()
            await to_thread(worker.join)
        db.client.close()


def bootstrap_admin(db, data, session):
    if db.users.find_one({"role": "admin"}, session=session) is None:
        insert(db, "users", user_fields(data, "admin"), session)


app = FastAPI(
    title="TaskFlow API",
    description="Project and Team Management System",
    version="1.0.0",
    lifespan=lifespan,
)
origins = [
    value.strip()
    for value in os.getenv(
        "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
rate_limit_requests, rate_limit_window = rate_limit_settings()
rate_limiter = RateLimiter(rate_limit_requests, rate_limit_window)


@app.middleware("http")
async def validate_browser_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if (
        request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and origin
        and origin not in origins
        and origin != str(request.base_url).rstrip("/")
    ):
        return JSONResponse({"detail": "Untrusted request origin"}, status_code=403)

    allowed, remaining, retry_after = rate_limiter.check(
        request.client.host if request.client else "unknown"
    )
    if not allowed:
        response = JSONResponse(
            {"detail": "Too many requests. Please retry later."},
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )
    else:
        response = await call_next(request)

    response.headers["Content-Security-Policy"] = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["X-RateLimit-Limit"] = str(rate_limit_requests)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    response.headers["X-RateLimit-Reset"] = str(retry_after)
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request, exc):
    errors = [
        {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
        for error in exc.errors()
    ]
    return JSONResponse(
        {"detail": "Please check the fields", "errors": errors}, status_code=422
    )


@app.exception_handler(DuplicateKeyError)
async def conflict_error(_request, _exc):
    return JSONResponse(
        {"detail": "An account with this email already exists"}, status_code=409
    )


@app.exception_handler(PyMongoError)
async def database_error(_request, exc):
    logging.getLogger(__name__).error("Database request failed: %s", type(exc).__name__)
    return JSONResponse(
        {"detail": "Database temporarily unavailable. Please retry."}, status_code=503
    )


@app.get("/")
def root():
    return {"message": "TaskFlow API is running"}


@app.get("/health")
def health_check(db: Database = Depends(get_db)):
    db.command("ping")
    return {"status": "healthy"}


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(collaboration.router)
app.include_router(analytics.router)
