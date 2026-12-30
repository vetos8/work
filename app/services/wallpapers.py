"""Каталог встроенных обоев рабочего стола."""

from __future__ import annotations

BUILTIN_WALLPAPERS = [
    {"id": "win10-blue", "title": "Windows 10", "url": "/static/img/wallpapers/win10-blue.svg"},
    {"id": "sunset", "title": "Закат", "url": "/static/img/wallpapers/sunset.svg"},
    {"id": "mountains", "title": "Горы", "url": "/static/img/wallpapers/mountains.svg"},
    {"id": "ocean", "title": "Океан", "url": "/static/img/wallpapers/ocean.svg"},
    {"id": "night", "title": "Ночной город", "url": "/static/img/wallpapers/night.svg"},
]

BUILTIN_IDS = {w["id"] for w in BUILTIN_WALLPAPERS}


def wallpaper_url(value: str | None) -> str:
    value = value or "win10-blue"
    if value.startswith("custom:"):
        filename = value[len("custom:"):]
        return f"/api/desktop/wallpaper/custom/{filename}"
    for item in BUILTIN_WALLPAPERS:
        if item["id"] == value:
            return item["url"]
    return BUILTIN_WALLPAPERS[0]["url"]
