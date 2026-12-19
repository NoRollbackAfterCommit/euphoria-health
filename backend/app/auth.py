"""Sign in with a one-time code (no passwords), JWT bearer tokens, and the current user."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.engine import Connection

from .config import settings
from .db import get_db, q, q1

bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    id: UUID
    org_id: UUID
    full_name: str
    kind: str  # staff | patient | family
    roles: list[str]
    language: str

    def has_role(self, *keys: str) -> bool:
        return any(k in self.roles for k in keys)


def issue_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=settings.jwt_ttl_minutes)}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def load_user(db: Connection, user_id: str) -> CurrentUser | None:
    u = q1(db, "select id, org_id, full_name, kind, preferred_language, status from core.app_user where id = :id", id=user_id)
    if not u or u["status"] != "active":
        return None
    roles = [r["key"] for r in q(db, "select r.key from core.user_role ur join core.role r on r.id = ur.role_id where ur.user_id = :id", id=user_id)]
    return CurrentUser(u["id"], u["org_id"], u["full_name"], u["kind"], roles, u["preferred_language"])


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Connection = Depends(get_db),
) -> CurrentUser:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue")
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session has ended. Sign in again")
    user = load_user(db, payload["sub"])
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This account is not active")
    return user


def staff_only(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    if user.kind != "staff":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Staff only")
    return user
