from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from pymongo.database import Database

from .. import schemas as s
from ..database import get_db, insert, transaction
from ..email_delivery import queue_sign_in
from ..models import now
from ..mutations import user_fields, write_as
from ..queries import (
    output,
)
from ..security import (
    DUMMY_PASSWORD_HASH,
    bearer,
    cookie_name,
    current_user,
    decrypt_cookie,
    decode_session,
    encrypt_cookie,
    new_session,
    passwords,
    secure_cookies,
    token_minutes,
    unauthorized,
)

router = APIRouter(prefix="/api")


@router.post(
    "/auth/register",
    response_model=s.UserOut,
    status_code=201,
    tags=["Authentication"],
)
def register(data: s.Registration, db: Database = Depends(get_db)):
    fields = user_fields(data, "developer")
    if data.phone is not None:
        fields["phone"] = data.phone
    return output(
        transaction(db, lambda session: insert(db, "users", fields, session)),
        "password_hash",
    )


@router.post("/auth/login", response_model=s.LoginOut, tags=["Authentication"])
def login(
    data: s.Login, request: Request, response: Response, db: Database = Depends(get_db)
):
    user = db.users.find_one({"email": str(data.email).lower()})
    password_hash = user["password_hash"] if user else DUMMY_PASSWORD_HASH
    valid_password = passwords.verify(data.password, password_hash)
    if not user or not user["active"] or not valid_password:
        raise unauthorized("Invalid email or password")

    signed_in_at = now()
    token, document = new_session(user["_id"], signed_in_at)

    def start_session(session):
        current = db.users.find_one(
            {"_id": user["_id"], "active": True, "password_hash": password_hash},
            session=session,
        )
        if current is None:
            raise unauthorized("Invalid email or password")
        db.auth_sessions.insert_one(document, session=session)
        if request.app.state.sign_in_mail_enabled:
            queue_sign_in(db, current, document["_id"], signed_in_at, session)
        return current

    user = transaction(db, start_session)
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        cookie_name(),
        encrypt_cookie(token),
        httponly=True,
        secure=secure_cookies(),
        samesite="strict",
        max_age=token_minutes() * 60,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": output(user, "password_hash"),
    }


@router.post("/auth/logout", tags=["Authentication"])
def logout(
    request: Request,
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Database = Depends(get_db),
):
    tokens = {decrypt_cookie(request.cookies.get(cookie_name()))}
    if credentials:
        tokens.add(credentials.credentials)
    for token in tokens - {None}:
        session = decode_session(token)
        if session is not None:
            db.auth_sessions.delete_one(session)
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(
        cookie_name(),
        httponly=True,
        samesite="strict",
        secure=secure_cookies(),
    )
    return {"message": "Signed out"}


@router.get("/auth/me", response_model=s.UserOut, tags=["Authentication"])
def me(user: dict = Depends(current_user)):
    return output(user, "password_hash")


@router.patch("/auth/me", response_model=s.UserOut, tags=["Authentication"])
def update_profile(
    data: s.ProfileUpdate,
    user: dict = Depends(current_user),
    db: Database = Depends(get_db),
):
    def update(session):
        db.users.update_one(
            {"_id": user["_id"]}, {"$set": {"name": data.name}}, session=session
        )
        return output(
            db.users.find_one({"_id": user["_id"]}, session=session), "password_hash"
        )

    return write_as(db, user, update)
