import base64
import binascii
import os
import re
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from time import monotonic
from uuid import uuid4

import jwt
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pymongo.database import Database

from .database import get_db

passwords = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = passwords.hash(token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)
COOKIE_ENCRYPTION_PREFIX = "v1."
COOKIE_KEY_SALT = b"taskflow-session-cookie-key-v1"
COOKIE_KEY_INFO = b"taskflow session cookie encryption"
COOKIE_NONCE_SIZE = 12
COOKIE_MAX_LENGTH = 4096


def secret():
    value = os.getenv("JWT_SECRET", "")
    if len(value) < 32 or value.startswith("replace-with-"):
        raise RuntimeError("JWT_SECRET must contain at least 32 characters")
    return value


def cookie_name():
    value = os.getenv("COOKIE_NAME", "taskflow_session").strip()
    if not re.fullmatch(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+", value):
        raise RuntimeError("COOKIE_NAME must be a valid non-empty cookie name")
    return value


def token_minutes():
    value = os.getenv("TOKEN_MINUTES", "120").strip()
    try:
        minutes = int(value)
    except ValueError as exc:
        raise RuntimeError("TOKEN_MINUTES must be a positive integer") from exc
    if minutes < 1:
        raise RuntimeError("TOKEN_MINUTES must be a positive integer")
    return minutes


def token_issuer():
    value = os.getenv("TOKEN_ISSUER", "taskflow").strip()
    if not value:
        raise RuntimeError("TOKEN_ISSUER must not be empty")
    return value


def validate_security_settings():
    secret()
    cookie_name()
    token_minutes()
    token_issuer()
    secure_cookies()
    rate_limit_settings()


def secure_cookies():
    value = os.getenv("COOKIE_SECURE", "true").strip().lower()
    if value not in {"true", "false"}:
        raise RuntimeError("COOKIE_SECURE must be either true or false")
    return value == "true"


def rate_limit_settings():
    values = {}
    for key, minimum in (
        ("RATE_LIMIT_REQUESTS", 1),
        ("RATE_LIMIT_WINDOW_SECONDS", 1),
    ):
        try:
            value = int(os.getenv(key, "100" if key == "RATE_LIMIT_REQUESTS" else "60").strip())
        except ValueError as exc:
            raise RuntimeError(f"{key} must be a positive integer") from exc
        if value < minimum:
            raise RuntimeError(f"{key} must be a positive integer")
        values[key] = value
    return values["RATE_LIMIT_REQUESTS"], values["RATE_LIMIT_WINDOW_SECONDS"]


class RateLimiter:
    def __init__(self, limit, window_seconds):
        self.limit = limit
        self.window_seconds = window_seconds
        self.requests = {}

    def check(self, key):
        now = monotonic()
        reset = now + self.window_seconds
        if len(self.requests) >= 10000:
            self.requests = {
                stored_key: window
                for stored_key, window in self.requests.items()
                if now < window[1]
            }
        count, expires_at = self.requests.get(key, (0, reset))
        if now >= expires_at:
            count = 0
            expires_at = now + self.window_seconds
        count += 1
        self.requests[key] = (count, expires_at)
        remaining = max(0, self.limit - count)
        return count <= self.limit, remaining, max(1, int(expires_at - now))


def _cookie_cipher():
    key = HKDF(
        algorithm=SHA256(),
        length=32,
        salt=COOKIE_KEY_SALT,
        info=COOKIE_KEY_INFO,
    ).derive(secret().encode("utf-8"))
    return AESGCM(key)


def encrypt_cookie(token):
    nonce = os.urandom(COOKIE_NONCE_SIZE)
    encrypted = _cookie_cipher().encrypt(
        nonce, token.encode("utf-8"), COOKIE_ENCRYPTION_PREFIX.encode("ascii")
    )
    payload = base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")
    return f"{COOKIE_ENCRYPTION_PREFIX}{payload}"


def decrypt_cookie(value):
    if (
        not isinstance(value, str)
        or not value.startswith(COOKIE_ENCRYPTION_PREFIX)
        or len(value) > COOKIE_MAX_LENGTH
    ):
        return None
    encoded = value[len(COOKIE_ENCRYPTION_PREFIX) :]
    try:
        payload = base64.b64decode(
            encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True
        )
        if len(payload) < COOKIE_NONCE_SIZE + 16:
            return None
        nonce, encrypted = payload[:COOKIE_NONCE_SIZE], payload[COOKIE_NONCE_SIZE:]
        token = _cookie_cipher().decrypt(
            nonce, encrypted, COOKIE_ENCRYPTION_PREFIX.encode("ascii")
        )
        return token.decode("utf-8")
    except (binascii.Error, InvalidTag, UnicodeDecodeError, ValueError, TypeError):
        return None


def unauthorized(detail="Please sign in again"):
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})


def new_session(user_id, signed_in_at):
    session_id = uuid4().hex
    expires_at = signed_in_at + timedelta(minutes=token_minutes())
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": session_id,
            "iss": token_issuer(),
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
            issuer=token_issuer(),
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
    token = (
        credentials.credentials
        if credentials
        else decrypt_cookie(request.cookies.get(cookie_name()))
    )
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
