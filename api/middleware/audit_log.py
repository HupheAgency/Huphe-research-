"""
Audit logging middleware.
IMPORTANT: Raw queries, source text, and document content are NEVER stored in logs.
Only hashed identifiers and non-sensitive metadata are logged.
"""
import hashlib
import logging
import uuid
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from api.models.db_models import AuditLog, AuditAction, User

logger = logging.getLogger("audit")


def _hash_sensitive(value: str) -> str:
    """SHA-256 hash of a sensitive string for audit purposes."""
    return hashlib.sha256(value.encode()).hexdigest()


async def log_action(
    db: AsyncSession,
    action: AuditAction,
    user: Optional[User] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[uuid.UUID] = None,
    query: Optional[str] = None,           # Will be hashed, never stored raw
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> None:
    """
    Write an audit log entry.
    - query is hashed before storage
    - metadata must NOT contain raw source text or document content
    """
    entry = AuditLog(
        user_id=user.id if user else None,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        query_hash=_hash_sensitive(query) if query else None,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata_=metadata or {},
    )
    db.add(entry)
    # Log to file (structured) — also without raw content
    logger.info(
        "AUDIT action=%s user=%s resource_type=%s resource_id=%s",
        action.value,
        user.email if user else "anonymous",
        resource_type,
        resource_id,
    )
    await db.flush()
