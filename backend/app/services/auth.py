import secrets

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.request_context import get_request_id
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User, UserRole
from app.repositories.observability import ObservabilityRepository
from app.repositories.users import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserRead, UserUpdateRequest

BOOTSTRAP_LOCK_ID = 1_713_273_819


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.observability = ObservabilityRepository(db)

    def register(self, payload: RegisterRequest) -> UserRead:
        if self.users.get_by_email(payload.email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

        self._lock_initial_admin_registration()
        user_count = self.db.scalar(select(func.count(User.id))) or 0
        if user_count == 0:
            if not self._valid_bootstrap_token(payload.bootstrap_token):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="A valid bootstrap token is required to create the initial administrator",
                )
            role = UserRole.admin
        else:
            role = UserRole.employee

        team = self.users.get_or_create_team(payload.team_name) if payload.team_name else None
        user = self.users.create(
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            team=team,
            role=role,
        )
        self.db.commit()
        return self._read_user(user)

    def _lock_initial_admin_registration(self) -> None:
        """Serialize the first-user decision on PostgreSQL to prevent two initial admins."""

        bind = self.db.get_bind()
        if bind.dialect.name == "postgresql":
            self.db.execute(
                text("SELECT pg_advisory_xact_lock(:lock_id)"),
                {"lock_id": BOOTSTRAP_LOCK_ID},
            )

    @staticmethod
    def _valid_bootstrap_token(provided_token: str | None) -> bool:
        configured_token = settings.bootstrap_admin_token
        if configured_token is None or provided_token is None:
            return False
        return secrets.compare_digest(provided_token, configured_token.get_secret_value())

    def login(self, payload: LoginRequest) -> TokenResponse:
        user = self.users.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        token = create_access_token(
            subject=str(user.id),
            claims={"role": user.role, "team_id": user.team_id},
        )
        return TokenResponse(access_token=token)

    def list_users(self) -> list[UserRead]:
        return [self._read_user(user) for user in self.users.list()]

    def update_user(self, user_id: int, payload: UserUpdateRequest) -> UserRead:
        user = self.users.get(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        try:
            role = UserRole(payload.role) if payload.role else None
        except ValueError:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unknown role")
        team = self.users.get_or_create_team(payload.team_name) if payload.team_name else None
        updated = self.users.update_role_team(user, role=role, team=team)
        self.observability.audit(
            request_id=get_request_id(),
            user_id=updated.id,
            action="user.update",
            resource_type="user",
            resource_id=str(updated.id),
            status="success",
            metadata_json=f'{{"role":"{updated.role}","team_id":{updated.team_id or "null"}}}',
        )
        self.db.commit()
        return self._read_user(updated)

    @staticmethod
    def _read_user(user: User) -> UserRead:
        return UserRead(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            team_id=user.team_id,
            team_name=user.team.name if user.team else None,
        )
