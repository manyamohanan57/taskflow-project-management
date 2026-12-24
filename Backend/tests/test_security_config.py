import pytest

from app.security import (
    RateLimiter,
    cookie_name,
    decrypt_cookie,
    encrypt_cookie,
    rate_limit_settings,
    secure_cookies,
    token_issuer,
    token_minutes,
    validate_security_settings,
)


def test_secure_cookies_default_to_secure(monkeypatch):
    monkeypatch.delenv("COOKIE_SECURE", raising=False)

    assert secure_cookies() is True


@pytest.mark.parametrize(("setting", "expected"), [("true", True), ("FALSE", False)])
def test_secure_cookies_accept_explicit_boolean_values(
    monkeypatch, setting, expected
):
    monkeypatch.setenv("COOKIE_SECURE", setting)

    assert secure_cookies() is expected


def test_secure_cookies_reject_invalid_values(monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "maybe")

    with pytest.raises(RuntimeError, match="COOKIE_SECURE must be either true or false"):
        secure_cookies()


def test_rate_limit_settings_use_defaults(monkeypatch):
    monkeypatch.delenv("RATE_LIMIT_REQUESTS", raising=False)
    monkeypatch.delenv("RATE_LIMIT_WINDOW_SECONDS", raising=False)

    assert rate_limit_settings() == (100, 60)


def test_rate_limiter_blocks_after_limit():
    limiter = RateLimiter(limit=2, window_seconds=60)

    assert limiter.check("127.0.0.1")[0] is True
    assert limiter.check("127.0.0.1")[0] is True
    allowed, remaining, _retry_after = limiter.check("127.0.0.1")

    assert allowed is False
    assert remaining == 0


def test_token_and_cookie_settings_use_existing_defaults(monkeypatch):
    for key in ("COOKIE_NAME", "TOKEN_MINUTES", "TOKEN_ISSUER"):
        monkeypatch.delenv(key, raising=False)

    assert cookie_name() == "taskflow_session"
    assert token_minutes() == 120
    assert token_issuer() == "taskflow"


def test_token_and_cookie_settings_read_environment(monkeypatch):
    monkeypatch.setenv("COOKIE_NAME", "custom_session")
    monkeypatch.setenv("TOKEN_MINUTES", "45")
    monkeypatch.setenv("TOKEN_ISSUER", "custom-taskflow")

    assert cookie_name() == "custom_session"
    assert token_minutes() == 45
    assert token_issuer() == "custom-taskflow"


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("COOKIE_NAME", "invalid cookie", "COOKIE_NAME"),
        ("TOKEN_MINUTES", "0", "TOKEN_MINUTES"),
        ("TOKEN_MINUTES", "one hour", "TOKEN_MINUTES"),
        ("TOKEN_ISSUER", "  ", "TOKEN_ISSUER"),
    ],
)
def test_invalid_token_and_cookie_settings_are_rejected(
    monkeypatch, key, value, message
):
    monkeypatch.setenv("JWT_SECRET", "test-only-signing-key-0123456789-abcdefgh")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv(key, value)

    with pytest.raises(RuntimeError, match=message):
        validate_security_settings()


def test_cookie_encryption_round_trips_without_exposing_the_jwt(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-signing-key-0123456789-abcdefgh")
    token = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature"

    encrypted = encrypt_cookie(token)

    assert encrypted != token
    assert token not in encrypted
    assert decrypt_cookie(encrypted) == token


def test_cookie_decryption_rejects_tampering(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-signing-key-0123456789-abcdefgh")
    encrypted = encrypt_cookie("signed-token")
    position = len("v1.") + 4
    replacement = "A" if encrypted[position] != "A" else "B"
    tampered = encrypted[:position] + replacement + encrypted[position + 1 :]

    assert decrypt_cookie(tampered) is None


def test_cookie_decryption_requires_the_original_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-only-signing-key-0123456789-abcdefgh")
    encrypted = encrypt_cookie("signed-token")
    monkeypatch.setenv("JWT_SECRET", "different-signing-key-0123456789-abcdef")

    assert decrypt_cookie(encrypted) is None
