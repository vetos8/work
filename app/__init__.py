"""Фабрика приложения WebOS-10."""

from __future__ import annotations

import secrets

from flask import Flask, abort, g, render_template, request, session
from flask_login import current_user, logout_user

from app.config import Config
from app.extensions import db, login_manager
from app.services.setup import ensure_directories
from app.utils import json_error


@login_manager.user_loader
def load_user(user_id: str):
    from app.models import User

    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith("/api/"):
        return json_error("Требуется авторизация", 401)
    from flask import redirect, url_for

    return redirect(url_for("auth.login"))


def create_app(config_object=Config) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(config_object)
    ensure_directories()

    db.init_app(app)
    login_manager.init_app(app)

    @app.before_request
    def protect_request():
        from app.services.auth import current_session

        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        g.csrf_token = session["csrf_token"]

        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
            if not supplied:
                supplied = (request.get_json(silent=True) or {}).get("csrf_token") if request.is_json else None
            if not supplied or not secrets.compare_digest(str(supplied), str(session["csrf_token"])):
                if request.path.startswith("/api/"):
                    return json_error("Недействительный CSRF-токен", 403)
                abort(403, description="Недействительный CSRF-токен")

        if current_user.is_authenticated:
            # Заблокированный пользователь или истёкшая сессия теряют доступ сразу.
            if current_user.is_blocked or current_session() is None:
                logout_user()
                session.pop("auth_token", None)
                if request.path.startswith("/api/"):
                    return json_error("Сессия недействительна, войдите снова", 401)

    @app.context_processor
    def inject_globals():
        from app.models import SystemSettings

        return {
            "csrf_token": session.get("csrf_token", ""),
            "system_name": SystemSettings.get().system_name,
        }

    @app.errorhandler(413)
    def too_large(_error):
        return json_error("Файл слишком большой (максимум 20 МБ)", 413)

    @app.errorhandler(403)
    def forbidden(error):
        message = getattr(error, "description", None) or "Доступ запрещён"
        if request.path.startswith("/api/"):
            return json_error(message, 403)
        return render_template("error.html", code=403, message=message), 403

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return json_error("Не найдено", 404)
        return render_template("error.html", code=404, message="Страница не найдена"), 404

    from app.routes import admin_bp, apps_bp, auth_bp, desktop_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(desktop_bp)
    app.register_blueprint(apps_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        from app.services.setup import init_database

        init_database()

    return app
