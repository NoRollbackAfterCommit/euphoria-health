"""Write to core.audit_log (append-only). Call on every approval, release, sign, export and settings change."""
import json
from typing import Any

from sqlalchemy.engine import Connection

from .auth import CurrentUser
from .db import run


def audit(db: Connection, user: CurrentUser, module: str, action: str, subject_table: str | None = None,
          subject_id: Any = None, before: dict | None = None, after: dict | None = None) -> None:
    run(
        db,
        """insert into core.audit_log (org_id, user_id, module, action, subject_table, subject_id, before, after)
           values (:org, :uid, :module, :action, :st, :sid, cast(:before as jsonb), cast(:after as jsonb))""",
        org=user.org_id, uid=user.id, module=module, action=action, st=subject_table,
        sid=str(subject_id) if subject_id else None,
        before=json.dumps(before, default=str) if before is not None else None,
        after=json.dumps(after, default=str) if after is not None else None,
    )
