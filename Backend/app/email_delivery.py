import logging
import os
import smtplib
import ssl
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from threading import Event
from uuid import uuid4

from pydantic import EmailStr, TypeAdapter
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from .models import now

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 4


@dataclass(frozen=True)
class SMTPSettings:
    host: str
    port: int
    security: str
    sender: str
    username: str
    password: str

    @classmethod
    def from_env(cls):
        host = os.getenv("SMTP_HOST", "").strip()
        if not host:
            return None
        security = os.getenv("SMTP_SECURITY", "starttls").strip().lower()
        if security not in {"starttls", "tls", "local"}:
            raise RuntimeError("SMTP_SECURITY must be starttls, tls or local")
        username = os.getenv("SMTP_USERNAME", "")
        password = os.getenv("SMTP_PASSWORD", "")
        if bool(username) != bool(password):
            raise RuntimeError("Configure both SMTP_USERNAME and SMTP_PASSWORD")
        if security == "local" and (
            host not in {"localhost", "127.0.0.1", "::1"} or username
        ):
            raise RuntimeError(
                "Plain SMTP is limited to unauthenticated loopback testing"
            )
        try:
            port = int(os.getenv("SMTP_PORT") or (465 if security == "tls" else 587))
            if not 1 <= port <= 65535:
                raise ValueError
            sender = TypeAdapter(EmailStr).validate_python(os.getenv("SMTP_FROM", ""))
        except ValueError:
            raise RuntimeError("Configure a valid SMTP_PORT and SMTP_FROM") from None
        return cls(host, port, security, str(sender), username, password)


def queue_sign_in(db, user, session_id, signed_in_at, session):
    db.sign_in_emails.insert_one(
        {
            "_id": session_id,
            "recipient": user["email"],
            "signed_in_at": signed_in_at,
            "available_at": signed_in_at,
            "expires_at": signed_in_at + timedelta(days=1),
            "attempts": 0,
            "lease": "",
        },
        session=session,
    )


def send_sign_in(settings, job):
    message = EmailMessage()
    message["From"] = settings.sender
    message["To"] = job["recipient"]
    message["Subject"] = "Successful sign-in to TaskFlow"
    timestamp = job["signed_in_at"].strftime("%Y-%m-%d %H:%M UTC")
    message.set_content(
        f"You successfully signed in to TaskFlow, your project and task management workspace, at {timestamp}.\n\n"
        "If this wasn't you, contact your workspace administrator.\n"
    )
    context = ssl.create_default_context()
    arguments = {"host": settings.host, "port": settings.port, "timeout": 8}
    if settings.security == "tls":
        transport = smtplib.SMTP_SSL(**arguments, context=context)
    else:
        transport = smtplib.SMTP(**arguments)
    with transport as smtp:
        if settings.security == "starttls":
            smtp.starttls(context=context)
        if settings.username:
            smtp.login(settings.username, settings.password)
        smtp.send_message(message)


def deliver_next(db, settings):
    timestamp = now()
    lease = uuid4().hex
    job = db.sign_in_emails.find_one_and_update(
        {
            "available_at": {"$lte": timestamp},
            "expires_at": {"$gt": timestamp},
            "attempts": {"$lt": MAX_ATTEMPTS},
        },
        {"$set": {"lease": lease, "available_at": timestamp + timedelta(minutes=2)}},
        sort=[("available_at", 1)],
        return_document=ReturnDocument.AFTER,
    )
    if job is None:
        return False
    claimed = {"_id": job["_id"], "lease": lease}
    try:
        send_sign_in(settings, job)
    except (OSError, smtplib.SMTPException) as error:
        attempts = job["attempts"] + 1
        logger.warning(
            "TaskFlow sign-in email attempt %s failed (%s)",
            attempts,
            type(error).__name__,
        )
        db.sign_in_emails.update_one(
            claimed,
            {
                "$inc": {"attempts": 1},
                "$set": {
                    "available_at": now() + timedelta(seconds=30 * 2 ** (attempts - 1))
                },
            },
        )
    else:
        db.sign_in_emails.delete_one(claimed)
    return True


def run_mail_worker(db, settings, stop: Event):
    while not stop.is_set():
        try:
            if deliver_next(db, settings):
                continue
        except PyMongoError as error:
            logger.warning("TaskFlow mail queue unavailable (%s)", type(error).__name__)
        stop.wait(2)
