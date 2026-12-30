"""SQLite/media backup and strictly validated offline restoration."""

import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from django.conf import settings
from django.core.management.base import CommandError
from django.db import connection, connections
from django.db.migrations.loader import MigrationLoader
from django.utils import timezone

MAX_BYTES = 1024**3
MAX_FILES = 10000


def make_backup():
    if connection.vendor != "sqlite":
        raise CommandError("Эта команда предназначена для SQLite.")
    output = tempfile.SpooledTemporaryFile(max_size=5 * 1024**2)
    with tempfile.TemporaryDirectory() as directory:
        snapshot = Path(directory) / "database.sqlite3"
        connection.ensure_connection()
        destination = sqlite3.connect(snapshot)
        try:
            connection.connection.backup(destination)
        finally:
            destination.close()
        count, total = 0, snapshot.stat().st_size
        if total > MAX_BYTES:
            output.close()
            raise CommandError("База превышает лимит 1 ГБ.")
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "manifest.json",
                json.dumps(
                    {
                        "version": "2.0",
                        "created_at": timezone.now().isoformat(),
                        "migrations": sorted(
                            [
                                list(pair)
                                for pair in MigrationLoader(
                                    connection
                                ).applied_migrations
                            ]
                        ),
                    }
                ),
            )
            archive.write(snapshot, "database.sqlite3")
            for path in (
                settings.MEDIA_ROOT.rglob("*") if settings.MEDIA_ROOT.exists() else []
            ):
                if path.is_file() and not path.is_symlink():
                    count += 1
                    total += path.stat().st_size
                    if count > MAX_FILES or total > MAX_BYTES:
                        output.close()
                        raise CommandError(
                            "Для объёма более 1 ГБ или 10000 файлов используйте системное резервное копирование."
                        )
                    archive.write(
                        path,
                        "media/" + path.relative_to(settings.MEDIA_ROOT).as_posix(),
                    )
    output.seek(0)
    return output


def restore_backup(source):
    """Caller must stop ALL web processes before invoking this function."""
    if connection.vendor != "sqlite":
        raise CommandError("Восстановление поддерживает SQLite.")
    expected = set(MigrationLoader(connection).applied_migrations)
    db_path = Path(connection.settings_dict["NAME"]).resolve()
    media_root = Path(settings.MEDIA_ROOT).resolve()
    backup_root = Path(settings.ORBIT_BACKUP_DIR).resolve()
    project = Path(settings.BASE_DIR).resolve()
    if (
        media_root == project
        or media_root in project.parents
        or db_path.is_relative_to(media_root)
        or backup_root.is_relative_to(media_root)
    ):
        raise CommandError(
            "MEDIA_ROOT должен быть отдельным каталогом, не содержащим проект, базу или резервные копии."
        )
    backup_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = timezone.now().strftime("%Y%m%d-%H%M%S-%f")
    with tempfile.TemporaryDirectory(dir=db_path.parent) as staging:
        staging = Path(staging)
        try:
            with zipfile.ZipFile(source) as archive:
                entries = archive.infolist()
                if (
                    len(entries) > MAX_FILES + 3
                    or sum(info.file_size for info in entries) > MAX_BYTES
                ):
                    raise CommandError("Архив слишком большой.")
                names = set()
                for info in entries:
                    path = PurePosixPath(info.filename)
                    if (
                        path.is_absolute()
                        or ".." in path.parts
                        or "\\" in info.filename
                        or ":" in info.filename
                        or any(part.endswith((".", " ")) for part in path.parts)
                        or info.filename in names
                    ):
                        raise CommandError(
                            "Небезопасные или повторяющиеся пути в архиве."
                        )
                    if info.filename not in [
                        "manifest.json",
                        "database.sqlite3",
                    ] and not info.filename.startswith("media/"):
                        raise CommandError("Неожиданный файл в архиве.")
                    if (info.external_attr >> 16) & 0o170000 == 0o120000:
                        raise CommandError("Символьные ссылки в архиве запрещены.")
                    names.add(info.filename)
                if not {"manifest.json", "database.sqlite3"} <= names:
                    raise CommandError("Отсутствует база или manifest.json.")
                manifest = json.loads(archive.read("manifest.json"))
                if (
                    manifest.get("version") != "2.0"
                    or {tuple(p) for p in manifest.get("migrations", [])} != expected
                ):
                    raise CommandError(
                        "Версия схемы архива не совпадает с установленной. Восстанавливайте той же версией проекта."
                    )
                archive.extractall(staging)
            staged_db = staging / "database.sqlite3"
            candidate = sqlite3.connect(staged_db)
            try:
                if candidate.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise CommandError("Повреждённая база данных.")
                if (
                    set(candidate.execute("SELECT app,name FROM django_migrations"))
                    != expected
                ):
                    raise CommandError(
                        "Список миграций в базе не совпадает с манифестом."
                    )
                # Restored source is executable code: require explicit superuser approval again.
                candidate.execute("UPDATE desktop_pythonapplication SET enabled=0")
                candidate.execute("DELETE FROM django_session")
                candidate.commit()
            finally:
                candidate.close()
        except (
            zipfile.BadZipFile,
            KeyError,
            ValueError,
            TypeError,
            AttributeError,
            sqlite3.DatabaseError,
        ) as exc:
            raise CommandError("Некорректная резервная копия.") from exc
        # Keep the previous state; restoration never deletes the prior DB or media.
        connections.close_all()
        old_db = backup_root / f"database-before-{stamp}.sqlite3"
        if db_path.exists():
            current = sqlite3.connect(db_path)
            previous = sqlite3.connect(old_db)
            try:
                current.backup(previous)
                # All web processes must be stopped; leave no stale WAL beside the new database.
                result = current.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
                if result[0] == 1:
                    raise CommandError("База занята. Остановите все веб-процессы.")
            finally:
                previous.close()
                current.close()
            os.chmod(old_db, 0o600)
        new_db = db_path.with_name(db_path.name + ".restore-tmp")
        shutil.copy2(staged_db, new_db)
        os.chmod(new_db, 0o600)
        media_root.parent.mkdir(parents=True, exist_ok=True)
        old_media = media_root.with_name(media_root.name + ".before-" + stamp)
        staged_media = staging / "media"
        staged_media.mkdir(exist_ok=True)
        moved = False
        try:
            if media_root.exists():
                media_root.rename(old_media)
                moved = True
            shutil.copytree(staged_media, media_root)
            os.replace(new_db, db_path)
        except Exception:
            if media_root.exists():
                shutil.rmtree(media_root)
            if moved:
                old_media.rename(media_root)
            if old_db.exists():
                shutil.copy2(old_db, db_path)
            raise
    return old_db
