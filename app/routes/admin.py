"""Административная панель: только для пользователей с ролью admin."""

import secrets
import shutil
from functools import wraps
from pathlib import Path

from flask import Blueprint, current_app, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import AuditLog, AuthSession, Note, SystemSettings, User, UserFile, utcnow
from app.services.audit import log_event
from app.utils import client_ip, json_error, json_ok, validate_password

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            return json_error("Доступ только для администраторов", 403)
        return view(*args, **kwargs)

    return wrapper


def _admin_count() -> int:
    return db.session.scalar(db.select(db.func.count()).select_from(User).where(User.role == "admin")) or 0


def _get_user(user_id: int) -> User | None:
    return db.session.get(User, user_id)


def _generate_password() -> str:
    while True:
        candidate = secrets.token_urlsafe(9)
        candidate = "".join(ch for ch in candidate if ch.isalnum())
        candidate = candidate + "7x"
        if validate_password(candidate) is None:
            return candidate


def _delete_user_files(user_id: int) -> None:
    root = Path(current_app.config["UPLOAD_DIR"]) / str(user_id)
    if root.exists():
        shutil.rmtree(root)


@admin_bp.get("/users")
@admin_required
def list_users():
    q = (request.args.get("q") or "").strip().lower()
    role = request.args.get("role", "")
    status = request.args.get("status", "")
    stmt = db.select(User).order_by(User.id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(db.or_(db.func.lower(User.username).like(like), db.func.lower(User.email).like(like)))
    if role in ("user", "admin"):
        stmt = stmt.where(User.role == role)
    if status == "blocked":
        stmt = stmt.where(User.is_blocked.is_(True))
    elif status == "active":
        stmt = stmt.where(User.is_blocked.is_(False))
    users = db.session.scalars(stmt).all()
    return json_ok({"users": [u.to_dict() for u in users], "total": len(users)})


@admin_bp.get("/users/<int:user_id>")
@admin_required
def get_user(user_id: int):
    user = _get_user(user_id)
    if user is None:
        return json_error("Пользователь не найден", 404)
    files = db.session.scalar(db.select(db.func.count()).select_from(UserFile).where(UserFile.user_id == user_id))
    notes = db.session.scalar(db.select(db.func.count()).select_from(Note).where(Note.user_id == user_id))
    return json_ok({"user": user.to_dict(), "files_count": files, "notes_count": notes})


@admin_bp.post("/users/<int:user_id>/block")
@admin_required
def set_blocked(user_id: int):
    user = _get_user(user_id)
    if user is None:
        return json_error("Пользователь не найден", 404)
    if user.id == current_user.id:
        return json_error("Нельзя заблокировать самого себя", 400)
    blocked = bool((request.get_json(silent=True) or {}).get("blocked", True))
    user.is_blocked = blocked
    if blocked:
        db.session.execute(db.delete(AuthSession).where(AuthSession.user_id == user.id))
    db.session.commit()
    log_event("user_block" if blocked else "user_unblock", f"{user.username}", current_user.id, client_ip())
    return json_ok({"user": user.to_dict()})


@admin_bp.post("/users/<int:user_id>/reset-password")
@admin_required
def reset_password(user_id: int):
    user = _get_user(user_id)
    if user is None:
        return json_error("Пользователь не найден", 404)
    data = request.get_json(silent=True) or {}
    password = data.get("password") or _generate_password()
    error = validate_password(password)
    if error:
        return json_error(error, 400)
    user.set_password(password)
    db.session.execute(db.delete(AuthSession).where(AuthSession.user_id == user.id))
    db.session.commit()
    log_event("password_reset", f"Сброшен пароль: {user.username}", current_user.id, client_ip())
    return json_ok({"temporary_password": password if not data.get("password") else None})


@admin_bp.post("/users/<int:user_id>/role")
@admin_required
def set_role(user_id: int):
    user = _get_user(user_id)
    if user is None:
        return json_error("Пользователь не найден", 404)
    role = (request.get_json(silent=True) or {}).get("role")
    if role not in ("user", "admin"):
        return json_error("Недопустимая роль", 400)
    if user.role == "admin" and role == "user" and _admin_count() <= 1:
        return json_error("Нельзя снять роль администратора с единственного администратора", 400)
    user.role = role
    db.session.commit()
    log_event("role_change", f"{user.username} -> {role}", current_user.id, client_ip())
    return json_ok({"user": user.to_dict()})


@admin_bp.delete("/users/<int:user_id>")
@admin_required
def delete_user(user_id: int):
    user = _get_user(user_id)
    if user is None:
        return json_error("Пользователь не найден", 404)
    if user.id == current_user.id:
        return json_error("Нельзя удалить самого себя", 400)
    if user.role == "admin" and _admin_count() <= 1:
        return json_error("Нельзя удалить единственного администратора", 400)
    username = user.username
    _delete_user_files(user.id)
    db.session.delete(user)
    db.session.commit()
    log_event("user_delete", username, current_user.id, client_ip())
    return json_ok()


@admin_bp.get("/stats")
@admin_required
def stats():
    now = utcnow()
    total = db.session.scalar(db.select(db.func.count()).select_from(User))
    blocked = db.session.scalar(db.select(db.func.count()).select_from(User).where(User.is_blocked.is_(True)))
    active_sessions = db.session.scalar(
        db.select(db.func.count()).select_from(AuthSession).where(AuthSession.expires_at > now)
    )
    recent = db.session.scalars(
        db.select(User).where(User.last_login.is_not(None)).order_by(User.last_login.desc()).limit(20)
    ).all()
    return json_ok(
        {
            "users_total": total,
            "users_blocked": blocked,
            "admins": _admin_count(),
            "active_sessions": active_sessions,
            "last_logins": [
                {"username": u.username, "last_login": u.last_login.isoformat()} for u in recent
            ],
        }
    )


@admin_bp.get("/content")
@admin_required
def content():
    files = db.session.scalars(db.select(UserFile).order_by(UserFile.created_at.desc()).limit(500)).all()
    notes = db.session.scalars(db.select(Note).order_by(Note.updated_at.desc()).limit(500)).all()
    owners = {u.id: u.username for u in db.session.scalars(db.select(User)).all()}

    def owner(item):
        return owners.get(item.user_id, "?")

    return json_ok(
        {
            "files": [{**f.to_dict(), "owner": owner(f)} for f in files],
            "notes": [{**n.to_dict(), "owner": owner(n)} for n in notes],
        }
    )


@admin_bp.delete("/files/<int:file_id>")
@admin_required
def delete_content_file(file_id: int):
    record = db.session.get(UserFile, file_id)
    if record is None:
        return json_error("Файл не найден", 404)
    target = Path(current_app.config["UPLOAD_DIR"]) / str(record.user_id) / record.path
    if target.is_file():
        target.unlink()
    db.session.delete(record)
    db.session.commit()
    log_event("admin_delete_file", record.path, current_user.id, client_ip())
    return json_ok()


@admin_bp.delete("/notes/<int:note_id>")
@admin_required
def delete_content_note(note_id: int):
    note = db.session.get(Note, note_id)
    if note is None:
        return json_error("Заметка не найдена", 404)
    db.session.delete(note)
    db.session.commit()
    log_event("admin_delete_note", f"id={note_id}", current_user.id, client_ip())
    return json_ok()


@admin_bp.get("/audit")
@admin_required
def audit():
    limit = min(max(int(request.args.get("limit", 200) or 200), 1), 1000)
    entries = db.session.scalars(db.select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit)).all()
    return json_ok({"entries": [e.to_dict() for e in entries]})


@admin_bp.route("/settings", methods=["GET", "PUT"])
@admin_required
def settings():
    s = SystemSettings.get()
    if request.method == "GET":
        return json_ok({"settings": s.to_dict()})
    data = request.get_json(silent=True) or {}
    if "allow_registration" in data:
        s.allow_registration = bool(data["allow_registration"])
    if "system_name" in data:
        name = str(data["system_name"]).strip()
        if not 1 <= len(name) <= 64:
            return json_error("Название: от 1 до 64 символов", 400)
        s.system_name = name
    if "session_lifetime_minutes" in data:
        try:
            minutes = int(data["session_lifetime_minutes"])
        except (TypeError, ValueError):
            return json_error("Срок сессии должен быть числом", 400)
        if not 5 <= minutes <= 60 * 24 * 7:
            return json_error("Срок сессии: от 5 минут до 7 дней", 400)
        s.session_lifetime_minutes = minutes
    db.session.commit()
    log_event("settings_change", str(data)[:500], current_user.id, client_ip())
    return json_ok({"settings": s.to_dict()})
