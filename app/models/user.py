"""Модель пользователя."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
from flask import current_app
from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="user")
    avatar: Mapped[str | None] = mapped_column(String(255), nullable=True)
    wallpaper: Mapped[str] = mapped_column(String(255), nullable=False, default="win10-blue")
    theme: Mapped[str] = mapped_column(String(16), nullable=False, default="dark")
    is_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sessions = relationship("AuthSession", back_populates="user", cascade="all, delete-orphan")
    files = relationship("UserFile", back_populates="user", cascade="all, delete-orphan")
    notes = relationship("Note", back_populates="user", cascade="all, delete-orphan")
    layout = relationship("DesktopLayout", back_populates="user", uselist=False, cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user", cascade="all, delete-orphan")

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_active(self) -> bool:  # Flask-Login
        return not self.is_blocked

    @property
    def is_authenticated(self) -> bool:  # Flask-Login
        return True

    @property
    def is_anonymous(self) -> bool:  # Flask-Login
        return False

    def get_id(self) -> str:
        return str(self.id)

    def set_password(self, password: str) -> None:
        rounds = current_app.config.get("BCRYPT_ROUNDS", 12) if current_app else 12
        self.password_hash = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt(rounds=rounds)
        ).decode("utf-8")
        self.failed_login_attempts = 0
        self.locked_until = None

    def check_password(self, password: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode("utf-8"), self.password_hash.encode("utf-8"))
        except (ValueError, AttributeError):
            return False

    @property
    def is_locked(self) -> bool:
        if not self.locked_until:
            return False
        until = self.locked_until
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        return until > utcnow()

    def register_failed_login(self) -> bool:
        """Увеличивает счётчик неудачных попыток. Возвращает True при блокировке."""
        self.failed_login_attempts = (self.failed_login_attempts or 0) + 1
        if self.failed_login_attempts >= MAX_FAILED_LOGINS:
            self.locked_until = utcnow() + timedelta(minutes=LOCKOUT_MINUTES)
            self.failed_login_attempts = 0
            return True
        return False

    def reset_login_attempts(self) -> None:
        self.failed_login_attempts = 0
        self.locked_until = None

    def to_dict(self, include_email: bool = True) -> dict:
        data = {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "avatar": self.avatar,
            "wallpaper": self.wallpaper,
            "theme": self.theme,
            "is_blocked": self.is_blocked,
            "must_change_password": self.must_change_password,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login": self.last_login.isoformat() if self.last_login else None,
        }
        if include_email:
            data["email"] = self.email
        return data
