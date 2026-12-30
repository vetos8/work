"""Модели раскладки рабочего стола, журнала аудита и системных настроек."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.user import utcnow


class DesktopLayout(db.Model):
    __tablename__ = "desktop_layouts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    icon_positions: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    user = relationship("User", back_populates="layout")

    def positions(self) -> dict:
        try:
            data = json.loads(self.icon_positions or "{}")
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}

    def set_positions(self, positions: dict) -> None:
        self.icon_positions = json.dumps(positions, ensure_ascii=False)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)

    user = relationship("User", back_populates="audit_logs")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.user.username if self.user else "система",
            "action": self.action,
            "details": self.details,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "ip": self.ip,
        }


class SystemSettings(db.Model):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    allow_registration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    system_name: Mapped[str] = mapped_column(String(64), nullable=False, default="WebOS-10")
    session_lifetime_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    @classmethod
    def get(cls) -> "SystemSettings":
        settings = db.session.get(cls, 1)
        if settings is None:
            settings = cls(id=1)
            db.session.add(settings)
            db.session.commit()
        return settings

    def to_dict(self) -> dict:
        return {
            "allow_registration": self.allow_registration,
            "system_name": self.system_name,
            "session_lifetime_minutes": self.session_lifetime_minutes,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
