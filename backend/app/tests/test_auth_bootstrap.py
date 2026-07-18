import pytest
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import func, select

from app.core.config import settings
from app.db.models import User, UserRole
from app.schemas.auth import RegisterRequest
from app.services.auth import AuthService

BOOTSTRAP_TOKEN = "a-secure-bootstrap-token-for-tests"


def registration(*, email: str, bootstrap_token: str | None = None) -> RegisterRequest:
    return RegisterRequest(
        email=email,
        password="StrongPass123!",
        full_name="Test User",
        team_name="Engineering",
        bootstrap_token=bootstrap_token,
    )


def test_initial_registration_requires_configured_token(db_session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "bootstrap_admin_token", SecretStr(BOOTSTRAP_TOKEN))

    with pytest.raises(HTTPException) as error:
        AuthService(db_session).register(registration(email="owner@example.com"))

    assert error.value.status_code == 403
    assert db_session.scalar(select(func.count(User.id))) == 0


def test_initial_registration_rejects_wrong_token(db_session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "bootstrap_admin_token", SecretStr(BOOTSTRAP_TOKEN))

    with pytest.raises(HTTPException) as error:
        AuthService(db_session).register(
            registration(email="owner@example.com", bootstrap_token="a-different-bootstrap-token")
        )

    assert error.value.status_code == 403


def test_valid_token_creates_only_initial_user_as_admin(db_session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "bootstrap_admin_token", SecretStr(BOOTSTRAP_TOKEN))
    service = AuthService(db_session)

    initial_user = service.register(
        registration(email="owner@example.com", bootstrap_token=BOOTSTRAP_TOKEN)
    )
    later_user = service.register(registration(email="employee@example.com"))

    assert initial_user.role == UserRole.admin.value
    assert later_user.role == UserRole.employee.value
