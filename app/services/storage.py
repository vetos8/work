"""Сервис файлового хранилища пользователей, аватаров и обоев."""

from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import UserFile, utcnow


class StorageError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def user_root(user_id: int) -> Path:
    root = Path(current_app.config["UPLOAD_DIR"]) / str(user_id)
    root.mkdir(parents=True, exist_ok=True)
    return root


def safe_join(base: Path, rel_path: str) -> Path:
    """Безопасное присоединение относительного пути (защита от path traversal)."""
    parts = [p for p in (rel_path or "").replace("\\", "/").split("/") if p and p not in (".", "..")]
    target = (base.joinpath(*parts)).resolve()
    base_resolved = base.resolve()
    if target != base_resolved and base_resolved not in target.parents:
        raise StorageError("Недопустимый путь", 400)
    return target


def _clean_name(name: str) -> str:
    name = secure_filename(name or "")
    if not name or name in (".", ".."):
        raise StorageError("Недопустимое имя файла", 400)
    return name[:180]


def allowed_extensions() -> set[str]:
    return set(current_app.config["ALLOWED_UPLOAD_EXTENSIONS"])


def list_user_files(user_id: int, folder: str = "") -> list[dict]:
    """Содержимое одной папки пользователя (без рекурсии)."""
    root = user_root(user_id)
    base = safe_join(root, folder)
    if not base.is_dir():
        raise StorageError("Папка не найдена", 404)
    items: list[dict] = []
    for path in base.iterdir():
        stat = path.stat()
        items.append(
            {
                "name": path.name,
                "path": path.relative_to(root).as_posix(),
                "type": "folder" if path.is_dir() else "file",
                "size": 0 if path.is_dir() else stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            }
        )
    items.sort(key=lambda x: (0 if x["type"] == "folder" else 1, x["name"].lower()))
    return items


def resolve_file(user_id: int, rel_path: str) -> Path:
    root = user_root(user_id)
    target = safe_join(root, rel_path)
    if not target.is_file():
        raise StorageError("Файл не найден", 404)
    return target


def save_upload(user_id: int, file_storage, folder: str = "") -> UserFile:
    if not file_storage or not file_storage.filename:
        raise StorageError("Файл не выбран", 400)

    filename = _clean_name(file_storage.filename)
    ext = Path(filename).suffix.lower()
    if ext not in allowed_extensions():
        raise StorageError(f"Расширение {ext or '(без расширения)'} не разрешено", 400)

    max_size = current_app.config["MAX_CONTENT_LENGTH"]
    file_storage.stream.seek(0, 2)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > max_size:
        raise StorageError("Файл превышает максимальный размер 20 МБ", 413)

    root = user_root(user_id)
    target_dir = safe_join(root, folder)
    if not target_dir.is_dir():
        raise StorageError("Папка не найдена", 404)

    target = target_dir / filename
    counter = 1
    while target.exists():
        target = target_dir / f"{Path(filename).stem}_{counter}{ext}"
        counter += 1

    file_storage.save(target)
    rel_path = target.relative_to(root).as_posix()
    record = UserFile(user_id=user_id, filename=target.name, path=rel_path, size=target.stat().st_size)
    db.session.add(record)
    db.session.commit()
    return record


def create_folder(user_id: int, folder: str, name: str) -> str:
    clean = _clean_name(name)
    root = user_root(user_id)
    base = safe_join(root, folder)
    if not base.is_dir():
        raise StorageError("Родительская папка не найдена", 404)
    target = base / clean
    if target.exists():
        raise StorageError("Папка с таким именем уже существует", 409)
    target.mkdir()
    return target.relative_to(root).as_posix()


def delete_path(user_id: int, rel_path: str) -> None:
    root = user_root(user_id)
    target = safe_join(root, rel_path)
    if target == root.resolve():
        raise StorageError("Нельзя удалить корневой каталог", 400)
    if not target.exists():
        raise StorageError("Файл или папка не найдены", 404)
    if target.is_dir():
        shutil.rmtree(target)
        prefix = target.relative_to(root).as_posix() + "/"
        for record in db.session.scalars(
            db.select(UserFile).where(UserFile.user_id == user_id, UserFile.path.like(prefix + "%"))
        ).all():
            db.session.delete(record)
    else:
        target.unlink()
        for record in db.session.scalars(
            db.select(UserFile).where(UserFile.user_id == user_id, UserFile.path == rel_path)
        ).all():
            db.session.delete(record)
    db.session.commit()


def save_image(user_id: int, file_storage, target_dir_key: str, prefix: str) -> str:
    """Сохраняет изображение аватара или обоев, возвращает имя файла."""
    if not file_storage or not file_storage.filename:
        raise StorageError("Файл не выбран", 400)
    ext = Path(file_storage.filename).suffix.lower()
    if ext not in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]:
        raise StorageError("Допустимы только PNG, JPG, JPEG, GIF, WebP", 400)
    file_storage.stream.seek(0, 2)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > current_app.config["MAX_AVATAR_SIZE"]:
        raise StorageError("Изображение превышает 2 МБ", 413)

    directory = Path(current_app.config[target_dir_key])
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"u{user_id}_{uuid.uuid4().hex}{ext}"
    file_storage.save(directory / filename)
    return filename


def remove_image(filename: str | None, target_dir_key: str) -> None:
    if not filename:
        return
    directory = Path(current_app.config[target_dir_key])
    target = safe_join(directory, filename)
    if target.is_file():
        target.unlink()
