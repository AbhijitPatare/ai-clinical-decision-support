"""
Audit logging service. Writes immutable audit trail entries both to
the database (queryable, joinable with users) and to a dedicated
audit log file (tamper-evidence / SIEM ingestion friendly).
"""
import uuid
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.audit_log import AuditLog


async def record_audit_event(
    db: AsyncSession,
    *,
    user_id: Optional[uuid.UUID],
    action: str,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    details: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)

    logger.bind(audit=True).info(
        f"user={user_id} action={action} resource={resource_type}:{resource_id} "
        f"ip={ip_address} details={details}"
    )
    return entry
