import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.core.auth import (
    SESSION_TTL_SECONDS,
    create_session_token,
    is_valid_session_token,
)
from app.main import app


def test_required_auth_rejects_missing_or_weak_secrets():
    with pytest.raises(ValidationError):
        Settings(auth_required=True, _env_file=None)
    with pytest.raises(ValidationError):
        Settings(
            auth_required=True,
            auth_password="short",
            auth_secret="too-short",
            _env_file=None,
        )

    settings = Settings(
        auth_required=True,
        auth_password="p" * 20,
        auth_secret="s" * 32,
        _env_file=None,
    )
    assert settings.auth_enabled


def test_session_token_signature_and_expiration():
    token = create_session_token("signing-secret", now=100)

    assert is_valid_session_token(token, "signing-secret", now=100)
    assert not is_valid_session_token(token, "different-secret", now=100)
    assert not is_valid_session_token(token, "signing-secret", now=100 + SESSION_TTL_SECONDS)
    assert not is_valid_session_token("not-a-token", "signing-secret", now=100)


def test_login_cookie_protects_api(monkeypatch):
    settings = Settings(
        auth_password="long-test-password",
        auth_secret="test-signing-secret",
        auth_cookie_secure=False,
    )
    original_overrides = app.dependency_overrides.copy()
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)

    try:
        assert client.get("/api/not-a-route").status_code == 401
        assert client.get("/api/auth/status").json() == {
            "enabled": True,
            "authenticated": False,
        }
        assert client.post("/api/auth/login", json={"password": "wrong"}).status_code == 401
        assert client.post(
            "/api/auth/login",
            json={"password": "long-test-password"},
        ).status_code == 200
        assert client.get("/api/auth/status").json()["authenticated"] is True
        assert client.get("/api/not-a-route").status_code == 404
        assert client.post("/api/auth/logout").status_code == 200
        assert client.get("/api/auth/status").json()["authenticated"] is False
        assert client.get("/api/not-a-route").status_code == 401
    finally:
        app.dependency_overrides = original_overrides
