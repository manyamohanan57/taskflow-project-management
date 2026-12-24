import os
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pymongo.database import Database

from .database import get_db

passwords = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = passwords.hash(token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)
COOKIE_NAME = "taskflow_session"
TOKEN_MINUTES = 120
TOKEN_ISSUER = "taskflow"


def secret():
    value = os.getenv("JWT_SECRET", "")
    if len(value) < 32 or value.startswith("replace-with-"):
        raise RuntimeError("JWT_SECRET must contain at least 32 characters")
    return value


def unauthorized(detail="Please sign in again"):
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})


def new_session(user_id, signed_in_at):
    session_id = uuid4().hex
    expires_at = signed_in_at + timedelta(minutes=TOKEN_MINUTES)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": session_id,
            "iss": TOKEN_ISSUER,
            "iat": signed_in_at,
            "exp": expires_at,
        },
        secret(),
        algorithm="HS256",
    )
    return token, {"_id": session_id, "user_id": user_id, "expires_at": expires_at}


def decode_session(token):
    if not token:
        return None
    try:
        claims = jwt.decode(
            token,
            secret(),
            algorithms=["HS256"],
            issuer=TOKEN_ISSUER,
            options={"require": ["sub", "jti", "iss", "exp", "iat"]},
        )
        user_id = int(claims["sub"])
        if not 1 <= user_id <= 2**63 - 1:
            return None
        return {"_id": claims["jti"], "user_id": user_id}
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
        return None


def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Database = Depends(get_db),
):
    token = credentials.credentials if credentials else request.cookies.get(COOKIE_NAME)
    session = decode_session(token)
    if session is None or not db.auth_sessions.find_one(
        session | {"expires_at": {"$gt": datetime.now(UTC)}}, {"_id": 1}
    ):
        raise unauthorized()
    user = db.users.find_one({"_id": session["user_id"], "active": True})
    if user is None:
        raise unauthorized()
    return user


def require_role(*roles):
    def authorized(user: dict = Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, "You do not have permission for this action")
        return user

    return authorized
