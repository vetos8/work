"""Рабочий стол, настройки пользователя, обои и аватар."""

import json
from pathlib import Path

from flask import Blueprint, current_app, render_template, request, send_from_directory
from flask_login import current_user, login_required

from app.extensions import db
from app.models import DesktopLayout, SystemSettings
from app.services import storage
from app.services.audit import log_event
from app.services.auth import default_icon_positions
from app.services.storage import StorageError
from app.services.wallpapers import BUILTIN_IDS, BUILTIN_WALLPAPERS, wallpaper_url
from app.utils import client_ip, json_error, json_ok, validate_password

desktop_bp = Blueprint("desktop", __name__)


def _layout() -> DesktopLayout:
    layout = current_user.layout
    if layout is None:
        layout = DesktopLayout(user_id=current_user.id)
        layout.set_positions(default_icon_positions())
        db.session.add(layout)
        db.session.commit()
    return layout


@desktop_bp.get("/desktop")
@login_required
def desktop_page():
    return render_template("desktop.html")


@desktop_bp.get("/api/desktop/state")
@login_required
def api_state():
    settings = SystemSettings.get()
    return json_ok(
        {
            "user": current_user.to_dict(),
            "is_admin": current_user.is_admin,
            "wallpaper": wallpaper_url(current_user.wallpaper),
            "wallpaper_id": current_user.wallpaper,
            "builtin_wallpapers": BUILTIN_WALLPAPERS,
            "icon_positions": _layout().positions(),
            "system": settings.to_dict(),
        }
    )


@desktop_bp.put("/api/desktop/layout")
@login_required
def api_layout():
    data = request.get_json(silent=True) or {}
    positions = data.get("positions")
    if not isinstance(positions, dict):
        return json_error("Ожидается объект positions", 400)
    clean = {}
    for key, value in positions.items():
        if isinstance(key, str) and len(key) <= 40 and isinstance(value, dict):
            try:
                clean[key] = {"x": int(value.get("x", 0)), "y": int(value.get("y", 0))}
            except (TypeError, ValueError):
                continue
    layout = _layout()
    layout.set_positions(clean)
    db.session.commit()
    return json_ok({"icon_positions": clean})


@desktop_bp.put("/api/desktop/settings")
@login_required
def api_settings():
    data = request.get_json(silent=True) or {}
    if "theme" in data:
        if data["theme"] not in ("light", "dark"):
            return json_error("Тема должна быть light или dark", 400)
        current_user.theme = data["theme"]
    if "wallpaper" in data:
        value = str(data["wallpaper"])
        if value not in BUILTIN_IDS:
            return json_error("Неизвестные обои", 400)
        current_user.wallpaper = value
    db.session.commit()
    return json_ok({"user": current_user.to_dict()})


@desktop_bp.post("/api/desktop/wallpaper")
@login_required
def api_upload_wallpaper():
    file = request.files.get("file")
    try:
        filename = storage.save_image(current_user.id, file, "WALLPAPER_DIR", "wp")
    except StorageError as exc:
        return json_error(str(exc), exc.status)
    storage.remove_image(
        current_user.wallpaper.split(":", 1)[1] if current_user.wallpaper.startswith("custom:") else None,
        "WALLPAPER_DIR",
    )
    current_user.wallpaper = f"custom:{filename}"
    db.session.commit()
    return json_ok({"wallpaper": wallpaper_url(current_user.wallpaper)})


@desktop_bp.get("/api/desktop/wallpaper/custom/<path:filename>")
@login_required
def api_custom_wallpaper(filename: str):
    directory = Path(current_app.config["WALLPAPER_DIR"])
    return send_from_directory(directory, Path(filename).name)


@desktop_bp.post("/api/profile/password")
@login_required
def api_change_password():
    data = request.get_json(silent=True) or {}
    if not current_user.check_password(data.get("current_password", "")):
        log_event("password_change_failed", "Неверный текущий пароль", current_user.id, client_ip())
        return json_error("Текущий пароль неверен", 400)
    if data.get("new_password") != data.get("confirm_password"):
        return json_error("Новые пароли не совпадают", 400)
    error = validate_password(data.get("new_password", ""))
    if error:
        return json_error(error, 400)
    current_user.set_password(data["new_password"])
    db.session.commit()
    log_event("password_change", "Пользователь сменил пароль", current_user.id, client_ip())
    return json_ok()


@desktop_bp.post("/api/profile/avatar")
@login_required
def api_upload_avatar():
    file = request.files.get("file")
    try:
        filename = storage.save_image(current_user.id, file, "AVATAR_DIR", "av")
    except StorageError as exc:
        return json_error(str(exc), exc.status)
    storage.remove_image(current_user.avatar, "AVATAR_DIR")
    current_user.avatar = filename
    db.session.commit()
    return json_ok({"user": current_user.to_dict()})


@desktop_bp.get("/api/profile/avatar")
@login_required
def api_get_avatar():
    if not current_user.avatar:
        return json_error("Аватар не задан", 404)
    return send_from_directory(Path(current_app.config["AVATAR_DIR"]), current_user.avatar)
