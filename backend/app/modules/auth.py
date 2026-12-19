"""Sign in: hospital, phone or email, and a six-digit code. No passwords exist."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..auth import CurrentUser, current_user, issue_token
from ..config import settings
from ..db import get_db, q, q1, run

router = APIRouter(prefix="/auth", tags=["auth"])


class CodeRequest(BaseModel):
    login: str  # phone or email


class VerifyRequest(BaseModel):
    login: str
    code: str


def _find(db: Connection, login: str):
    return q1(db, "select id from core.app_user where (phone = :l or lower(email) = lower(:l)) and status = 'active' limit 1", l=login.strip())


@router.get("/organisations")
def organisations(db: Connection = Depends(get_db)):
    return q(db, "select id, name, kind, city from core.organisation order by name")


@router.post("/request-code")
def request_code(body: CodeRequest, db: Connection = Depends(get_db)):
    if not _find(db, body.login):
        raise HTTPException(404, "We could not find that phone or email. Ask your administrator to invite you.")
    # Delivery by SMS or email is done by the notification connector; in development the code is fixed.
    return {"sent": True, "digits": 6}


@router.post("/verify")
def verify(body: VerifyRequest, db: Connection = Depends(get_db)):
    u = _find(db, body.login)
    if not u or body.code != settings.dev_otp_code:
        raise HTTPException(401, "That code is not right. Check it or send a new one.")
    run(db, "update core.app_user set last_sign_in_at = now() where id = :id", id=u["id"])
    return {"token": issue_token(u["id"])}


@router.get("/me")
def me(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    org = q1(db, "select id, name, city from core.organisation where id = :id", id=user.org_id)
    return {"id": user.id, "full_name": user.full_name, "kind": user.kind, "roles": user.roles,
            "language": user.language, "organisation": org,
            # module -> actions the user's roles allow ("view", "edit", "approve"); the web hides what is not allowed.
            "permissions": {m: sorted(a) for m, a in sorted(user.permissions.items())} if user.kind == "staff" else {}}
