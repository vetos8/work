"""Инициализация базы данных и служебных каталогов."""

from __future__ import annotations

from pathlib import Path

from app import config
from app.extensions import db
from app.models import SystemSettings, User


def ensure_directories() -> None:
    for key in ("DATA_DIR", "UPLOAD_DIR", "AVATAR_DIR", "WALLPAPER_DIR", "LOG_DIR"):
        Path(config.Config.__dict__[key]).mkdir(parents=True, exist_ok=True)


def init_database() -> None:
    ensure_directories()
    db.create_all()
    SystemSettings.get()
