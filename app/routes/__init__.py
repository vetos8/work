"""Blueprint'ы маршрутов WebOS-10."""

from app.routes.admin import admin_bp
from app.routes.apps import apps_bp
from app.routes.auth import auth_bp
from app.routes.desktop import desktop_bp

__all__ = ["admin_bp", "apps_bp", "auth_bp", "desktop_bp"]
