"""Конфигурация WebOS-10, загружаемая из переменных окружения / .env."""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _database_uri() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        return url
    db_path = BASE_DIR / "data" / "webos10.db"
    return f"sqlite:///{db_path}"


class Config:
    BASE_DIR = BASE_DIR
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))
    SESSION_LIFETIME_MINUTES = int(os.environ.get("SESSION_LIFETIME_MINUTES", "60"))
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=SESSION_LIFETIME_MINUTES)
    FLASK_DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() in ("1", "true", "yes")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0").lower() in ("1", "true", "yes")

    BCRYPT_ROUNDS = 12
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20 МБ
    MAX_AVATAR_SIZE = 2 * 1024 * 1024  # 2 МБ

    DATA_DIR = BASE_DIR / "data"
    UPLOAD_DIR = DATA_DIR / "uploads"
    AVATAR_DIR = DATA_DIR / "avatars"
    WALLPAPER_DIR = DATA_DIR / "wallpapers"
    LOG_DIR = BASE_DIR / "logs"

    ALLOWED_UPLOAD_EXTENSIONS = {
        ".txt", ".md", ".json", ".csv", ".log", ".py", ".js", ".css", ".html",
        ".xml", ".yaml", ".yml", ".ini", ".pdf", ".png", ".jpg", ".jpeg",
        ".gif", ".webp", ".svg", ".zip", ".doc", ".docx", ".xls", ".xlsx",
    }
    ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
