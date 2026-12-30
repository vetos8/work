"""Вспомогательные функции: ответы API, валидация, клиентский IP."""

from __future__ import annotations

import re
from typing import Any

from flask import jsonify, request

USERNAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁё0-9_.-]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def json_ok(data: dict[str, Any] | None = None, status: int = 200, **extra):
    payload = {"ok": True}
    if data:
        payload.update(data)
    payload.update(extra)
    return jsonify(payload), status


def json_error(message: str, status: int = 400, **extra):
    payload = {"ok": False, "error": message}
    payload.update(extra)
    return jsonify(payload), status


def client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.remote_addr or "unknown")[:64]


def validate_username(username: str) -> str | None:
    if not USERNAME_RE.match(username or ""):
        return "Логин должен содержать 3–32 символа (буквы, цифры, _, ., -)"
    return None


def validate_email(email: str) -> str | None:
    if not email or len(email) > 255 or not EMAIL_RE.match(email):
        return "Укажите корректный e-mail"
    return None


def validate_password(password: str) -> str | None:
    if not password or len(password) < 8:
        return "Пароль должен содержать минимум 8 символов"
    if not re.search(r"[A-Za-zА-Яа-яЁё]", password) or not re.search(r"\d", password):
        return "Пароль должен содержать буквы и цифры"
    return None
