import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .database import get_db
from .models import User

passwords = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)
COOKIE_NAME = "taskflow_session"
TOKEN_MINUTES = 120


def secret():
    value = os.getenv("JWT_SECRET", "")
    if len(value) < 32 or value.startswith("replace-with-"):
        raise RuntimeError("JWT_SECRET must contain at least 32 characters")
    return value


def issue_token(user_id: int):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(minutes=TOKEN_MINUTES),
        },
        secret(),
        algorithm="HS256",
    )


def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    token = credentials.credentials if credentials else request.cookies.get(COOKIE_NAME)
    try:
        if not token:
            raise ValueError("Missing token")
        payload = jwt.decode(
            token,
            secret(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "iat"]},
        )
        user = db.get(User, int(payload["sub"]))
    except (jwt.InvalidTokenError, ValueError, TypeError):
        user = None
    if not user or not user.active:
        raise HTTPException(
            401, "Please sign in again", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


def require_role(*roles):
    def authorized(user: User = Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403, "You do not have permission for this action")
        return user

    return authorized
