"""Регистрация, вход, выход и экран блокировки."""

from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.models import SystemSettings
from app.services.audit import log_event
from app.services.auth import authenticate, create_session, create_user, revoke_current_session
from app.utils import client_ip, json_error, json_ok

auth_bp = Blueprint("auth", __name__)


def _payload() -> dict:
    return request.get_json(silent=True) or request.form.to_dict()


@auth_bp.get("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("desktop.desktop_page"))
    return redirect(url_for("auth.login"))


@auth_bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("desktop.desktop_page"))
    return render_template("lockscreen.html")


@auth_bp.post("/api/auth/login")
def api_login():
    data = _payload()
    user, error, status = authenticate(data.get("login", ""), data.get("password", ""), client_ip())
    if error:
        return json_error(error, status)
    login_user(user, remember=False)
    create_session(user, client_ip(), request.headers.get("User-Agent"))
    return json_ok({"user": user.to_dict()})


@auth_bp.post("/api/auth/register")
def api_register():
    if not SystemSettings.get().allow_registration:
        return json_error("Регистрация отключена администратором", 403)
    data = _payload()
    if data.get("password") != data.get("password_confirm"):
        return json_error("Пароли не совпадают", 400)
    user, error = create_user(data.get("username", ""), data.get("email", ""), data.get("password", ""), role="user")
    if error:
        return json_error(error, 400)
    log_event("register", f"Регистрация пользователя {user.username}", user.id, client_ip())
    return json_ok({"user": user.to_dict()}, 201)


@auth_bp.post("/api/auth/logout")
@login_required
def api_logout():
    user_id = current_user.id
    revoke_current_session()
    logout_user()
    log_event("logout", "Выход из системы", user_id, client_ip())
    return json_ok()


@auth_bp.get("/api/auth/me")
def api_me():
    if not current_user.is_authenticated:
        return json_error("Требуется авторизация", 401)
    return json_ok({"user": current_user.to_dict()})
