"""Сервис аутентификации, регистрации и управления сессиями."""

from __future__ import annotations

import secrets
from datetime import timedelta

from flask import current_app, session as flask_session
from sqlalchemy import func, or_

from app.extensions import db
from app.models import AuthSession, DesktopLayout, SystemSettings, User, utcnow
from app.utils import validate_email, validate_password, validate_username
from app.services.audit import log_event


def default_icon_positions() -> dict:
    return {
        "explorer": {"x": 16, "y": 16},
        "notepad": {"x": 16, "y": 116},
        "calculator": {"x": 16, "y": 216},
        "browser": {"x": 16, "y": 316},
        "settings": {"x": 16, "y": 416},
        "taskmgr": {"x": 16, "y": 516},
        "admin": {"x": 16, "y": 616},
    }


def create_user(
    username: str,
    email: str,
    password: str,
    role: str = "user",
    must_change_password: bool = False,
) -> tuple[User | None, str | None]:
    """Создаёт пользователя, раскладку рабочего стола и его каталог."""
    username = (username or "").strip()
    email = (email or "").strip().lower()
    for check in (
        validate_username(username),
        validate_email(email),
        validate_password(password),
    ):
        if check:
            return None, check
    if role not in ("user", "admin"):
        return None, "Недопустимая роль"

    if db.session.scalar(db.select(User).where(func.lower(User.username) == username.lower())):
        return None, "Пользователь с таким логином уже существует"
    if db.session.scalar(db.select(User).where(func.lower(User.email) == email.lower())):
        return None, "Пользователь с таким e-mail уже существует"

    user = User(
        username=username,
        email=email,
        role=role,
        must_change_password=must_change_password,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    layout = DesktopLayout(user_id=user.id)
    layout.set_positions(default_icon_positions())
    db.session.add(layout)
    db.session.commit()
    return user, None


def authenticate(login: str, password: str, ip: str | None = None) -> tuple[User | None, str | None, int]:
    """Возвращает (пользователь, ошибка, HTTP-статус)."""
    login = (login or "").strip()
    user = db.session.scalar(
        db.select(User).where(or_(func.lower(User.username) == login.lower(), func.lower(User.email) == login.lower()))
    )
    if user is None:
        log_event("login_failed", f"Неизвестный логин: {login}", ip=ip)
        return None, "Неверный логин или пароль", 401
    if user.is_blocked:
        log_event("login_failed", f"Заблокированная учётная запись: {user.username}", user.id, ip)
        return None, "Учётная запись заблокирована администратором", 403
    if user.is_locked:
        log_event("login_failed", f"Временная блокировка: {user.username}", user.id, ip)
        return None, "Слишком много неудачных попыток. Повторите через 15 минут.", 423

    if not user.check_password(password or ""):
        locked = user.register_failed_login()
        db.session.commit()
        log_event(
            "login_failed",
            f"Неверный пароль для {user.username}" + (" (аккаунт заблокирован на 15 мин)" if locked else ""),
            user.id,
            ip,
        )
        if locked:
            return None, "Слишком много неудачных попыток. Вход заблокирован на 15 минут.", 423
        return None, "Неверный логин или пароль", 401

    user.reset_login_attempts()
    user.last_login = utcnow()
    db.session.commit()
    log_event("login", f"Вход пользователя {user.username}", user.id, ip)
    return user, None, 200


def create_session(user: User, ip: str | None = None, user_agent: str | None = None) -> str:
    minutes = SystemSettings.get().session_lifetime_minutes
    token = secrets.token_urlsafe(48)
    sess = AuthSession(
        user_id=user.id,
        token=token,
        expires_at=utcnow() + timedelta(minutes=minutes),
        ip=ip,
        user_agent=(user_agent or "")[:255],
    )
    db.session.add(sess)
    db.session.commit()
    flask_session["auth_token"] = token
    flask_session.permanent = True
    return token


def current_session() -> AuthSession | None:
    from flask_login import current_user

    token = flask_session.get("auth_token")
    if not token or not current_user.is_authenticated:
        return None
    sess = db.session.scalar(db.select(AuthSession).where(AuthSession.token == token))
    if sess is None or sess.is_expired or sess.user_id != current_user.id:
        return None
    return sess


def revoke_current_session() -> None:
    token = flask_session.pop("auth_token", None)
    if token:
        sess = db.session.scalar(db.select(AuthSession).where(AuthSession.token == token))
        if sess:
            db.session.delete(sess)
            db.session.commit()
