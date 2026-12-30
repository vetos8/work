"""Сервис журналирования событий (аудит)."""

from __future__ import annotations

from flask import request

from app.extensions import db
from app.models import AuditLog
from app.utils import client_ip


def log_event(
    action: str,
    details: str = "",
    user_id: int | None = None,
    ip: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        details=(details or "")[:2000],
        ip=ip or (client_ip() if request else None),
    )
    db.session.add(entry)
    db.session.commit()
    return entry
