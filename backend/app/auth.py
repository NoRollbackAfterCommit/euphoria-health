"""Sign in with a one-time code (no passwords), JWT bearer tokens, and the current user."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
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
    permissions: dict[str, set[str]] = field(default_factory=dict)  # module -> {"view", "edit", "approve"}

    def has_role(self, *keys: str) -> bool:
        return any(k in self.roles for k in keys)

    def can(self, module: str, action: str = "view") -> bool:
        return action in self.permissions.get(module, ())


def issue_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=settings.jwt_ttl_minutes)}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def load_user(db: Connection, user_id: str) -> CurrentUser | None:
    u = q1(db, "select id, org_id, full_name, kind, preferred_language, status from core.app_user where id = :id", id=user_id)
    if not u or u["status"] != "active":
        return None
    roles = [r["key"] for r in q(db, "select r.key from core.user_role ur join core.role r on r.id = ur.role_id where ur.user_id = :id", id=user_id)]
    perms: dict[str, set[str]] = {}
    for p in q(db, """select distinct rp.module, rp.action from core.user_role ur join core.role_permission rp on rp.role_id = ur.role_id
                       where ur.user_id = :id""", id=user_id):
        perms.setdefault(p["module"], set()).add(p["action"])
    return CurrentUser(u["id"], u["org_id"], u["full_name"], u["kind"], roles, u["preferred_language"], perms)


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


# ------------------------------------------------------------------ Role-based access (core.role_permission)

MODULE_LABELS = {"platform": "administration", "reports": "Lab Reports", "claims": "Claims", "aftercare": "Aftercare",
                 "scribe": "Scribe", "infection": "Infection Watch", "physio": "Physio", "eldercare": "Elder Care"}
ACTION_WORDS = {"view": "open", "edit": "make changes in", "approve": "approve in"}
READ_METHODS = {"GET", "HEAD", "OPTIONS"}


def _deny(module: str, action: str) -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN,
                         f"Your role cannot {ACTION_WORDS.get(action, action)} {MODULE_LABELS.get(module, module)}. Ask your administrator for access.")


def check(user: CurrentUser, module: str, action: str = "view") -> None:
    """Raise 403 unless one of the user's roles allows `action` in `module`."""
    if user.kind != "staff":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This is for hospital staff only")
    if not user.can(module, action):
        raise _deny(module, action)


def require(module: str, action: str = "view"):
    """Endpoint dependency: staff whose roles allow `action` in `module`.

    Use as `user: CurrentUser = Depends(require("claims", "approve"))` or in `dependencies=[...]`."""
    def dep(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        check(user, module, action)
        return user
    dep.__name__ = f"require_{module}_{action}"
    return dep


def module_access(module: str):
    """Router-level dependency for a module's staff screens.

    Staff need "view" for reads and "edit" for changes (stricter "approve" is added on the endpoints that approve).
    Patients and family pass through here: their app endpoints check core.patient_app_link themselves, and every
    staff endpoint already refuses them with `staff_only`."""
    def dep(request: Request, user: CurrentUser = Depends(current_user)) -> None:
        if user.kind != "staff":
            return
        check(user, module, "view" if request.method in READ_METHODS else "edit")
    dep.__name__ = f"module_access_{module}"
    return dep


def linked_patient_ids(db: Connection, user: CurrentUser) -> list:
    """Patients this app user may see: themselves or family linked through core.patient_app_link."""
    return [r["patient_id"] for r in q(db, "select patient_id from core.patient_app_link where user_id = :u", u=user.id)]
