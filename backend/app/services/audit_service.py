from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.models.models import AuditLog


def log_audit(
    db: Session,
    action: str,
    resource: str,
    user_id: Optional[int] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> None:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource=resource,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    db.commit()
