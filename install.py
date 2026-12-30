#!/usr/bin/env python3
"""Автоустановщик WebOS-10.

Запуск:  python install.py
Флаги:   --non-interactive  (логин/e-mail/пароль администратора берутся из переменных
                             WEBOS_ADMIN_LOGIN, WEBOS_ADMIN_EMAIL, WEBOS_ADMIN_PASSWORD)
         --no-venv          (не создавать и не использовать виртуальное окружение)

Что делает установщик:
  1. проверяет версию Python (не ниже 3.10);
  2. при необходимости создаёт venv и перезапускается внутри него;
  3. устанавливает зависимости из requirements.txt;
  4. генерирует .env (секретный ключ, параметры БД, порт);
  5. создаёт служебные каталоги и инициализирует БД;
  6. интерактивно создаёт администратора (пароль вводится скрыто, с подтверждением);
  7. идемпотентен: повторный запуск предлагает пропустить или сбросить администратора;
  8. пишет журнал в install.log и при ошибке откатывает созданные данные.
"""

from __future__ import annotations

import getpass
import importlib.util
import logging
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
ENV_FILE = ROOT / ".env"
REQUIREMENTS = ROOT / "requirements.txt"
LOG_FILE = ROOT / "install.log"
MIN_PYTHON = (3, 10)
REQUIRED_MODULES = ["flask", "flask_login", "flask_sqlalchemy", "sqlalchemy", "bcrypt", "dotenv", "werkzeug"]

log = logging.getLogger("webos10.install")


class InstallError(Exception):
    pass


class Rollback:
    """Отслеживает созданное в ходе установки, чтобы откатить его при ошибке."""

    def __init__(self) -> None:
        self.files: list[Path] = []
        self.dirs: list[Path] = []

    def file(self, path: Path) -> None:
        if not path.exists():
            self.files.append(path)

    def directory(self, path: Path) -> None:
        if not path.exists():
            self.dirs.append(path)

    def run(self) -> None:
        for path in reversed(self.files):
            try:
                if path.exists():
                    path.unlink()
                    log.info("Откат: удалён файл %s", path)
            except OSError as exc:
                log.warning("Откат: не удалось удалить %s: %s", path, exc)
        for path in reversed(self.dirs):
            try:
                if path.exists():
                    shutil.rmtree(path)
                    log.info("Откат: удалён каталог %s", path)
            except OSError as exc:
                log.warning("Откат: не удалось удалить %s: %s", path, exc)


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8")],
    )
    log.info("=== Запуск установки WebOS-10 (Python %s) ===", sys.version.split()[0])


def say(message: str, ok: bool = True) -> None:
    mark = "[✔]" if ok else "[✘]"
    print(f"{mark} {message}" if ok is not None else message)
    log.info(message)


def check_python() -> None:
    if sys.version_info < MIN_PYTHON:
        raise InstallError(
            f"Нужен Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} или новее, найден {sys.version.split()[0]}."
        )
    say(f"Python {sys.version.split()[0]} обнаружен")


def in_virtualenv() -> bool:
    return sys.prefix != sys.base_prefix


def venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def ensure_venv(rollback: Rollback) -> None:
    """Создаёт venv и перезапускает установщик внутри него, если это ещё не сделано."""
    if in_virtualenv() or "--no-venv" in sys.argv:
        return
    if not venv_python().exists():
        say("Создание виртуального окружения .venv …")
        rollback.directory(VENV_DIR)
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)
    say("Виртуальное окружение готово")
    log.info("Перезапуск установщика внутри .venv")
    sys.stdout.flush()  # os.execv не сбрасывает буферы stdout
    os.execv(str(venv_python()), [str(venv_python()), str(Path(__file__).resolve()), *sys.argv[1:]])


def install_dependencies() -> None:
    missing = [m for m in REQUIRED_MODULES if importlib.util.find_spec(m) is None]
    if not missing:
        say("Зависимости установлены")
        return
    log.info("Не хватает модулей: %s", ", ".join(missing))
    say("Установка зависимостей из requirements.txt …", ok=None)
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", "-r", str(REQUIREMENTS)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        log.error("pip: %s", result.stderr.strip())
        raise InstallError("Не удалось установить зависимости. Подробности в install.log.")
    say("Зависимости установлены")


def ask(prompt: str, default: str | None = None, non_interactive_value: str | None = None) -> str:
    if non_interactive_value is not None:
        return non_interactive_value
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or (default or "")


def write_env(rollback: Rollback, port: int, host: str) -> None:
    if ENV_FILE.exists():
        say(".env уже существует — используется текущая конфигурация")
        return
    rollback.file(ENV_FILE)
    content = "\n".join(
        [
            "# Сгенерировано установщиком WebOS-10. Не коммитьте этот файл.",
            f"SECRET_KEY={secrets.token_hex(32)}",
            f"DATABASE_URL=sqlite:///{(ROOT / 'data' / 'webos10.db').as_posix()}",
            f"HOST={host}",
            f"PORT={port}",
            "SESSION_LIFETIME_MINUTES=60",
            "FLASK_DEBUG=false",
            "",
        ]
    )
    ENV_FILE.write_text(content, encoding="utf-8")
    try:
        os.chmod(ENV_FILE, 0o600)
    except OSError:
        pass
    say("Конфигурация сохранена (.env)")


def prepare_directories(rollback: Rollback) -> None:
    for name in ("data", "data/uploads", "data/avatars", "data/wallpapers", "logs"):
        path = ROOT / name
        rollback.directory(path)
        path.mkdir(parents=True, exist_ok=True)
    say("Служебные каталоги созданы (data/, logs/)")


def load_app(rollback: Rollback):
    db_path = ROOT / "data" / "webos10.db"
    rollback.file(db_path)
    from app import create_app  # импорт только после установки зависимостей и .env
    from app.extensions import db
    from app.models import User
    from app.services.setup import init_database

    app = create_app()
    with app.app_context():
        init_database()
        admins = db.session.scalars(db.select(User).where(User.role == "admin")).all()
        return app, admins


def prompt_password(non_interactive_value: str | None) -> str:
    from app.utils import validate_password

    if non_interactive_value is not None:
        error = validate_password(non_interactive_value)
        if error:
            raise InstallError(f"Пароль администратора: {error}")
        return non_interactive_value
    while True:
        first = getpass.getpass("Пароль: ")
        error = validate_password(first)
        if error:
            print(f"  ✘ {error}")
            continue
        second = getpass.getpass("Повторите пароль: ")
        if first != second:
            print("  ✘ Пароли не совпадают, попробуйте снова")
            continue
        return first


def create_admin(app, non_interactive: bool) -> str:
    from app.services.auth import create_user

    print("--- Создание администратора ---")
    while True:
        login = ask(
            "Логин администратора",
            "admin",
            os.environ.get("WEBOS_ADMIN_LOGIN") if non_interactive else None,
        )
        email = ask(
            "E-mail",
            None,
            os.environ.get("WEBOS_ADMIN_EMAIL") if non_interactive else None,
        )
        password = prompt_password(os.environ.get("WEBOS_ADMIN_PASSWORD") if non_interactive else None)
        with app.app_context():
            user, error = create_user(login, email, password, role="admin")
        if error is None:
            say("Администратор создан")
            log.info("Создан администратор %s", login)
            return login
        print(f"  ✘ {error}")
        if non_interactive:
            raise InstallError(error)


def reset_admin(app, admins, non_interactive: bool) -> None:
    from app.extensions import db
    from app.models import AuthSession

    names = ", ".join(a.username for a in admins)
    print(f"Администраторы уже есть: {names}")
    print("  1 — пропустить установку администратора")
    print("  2 — сбросить пароль существующего администратора")
    print("  3 — создать нового администратора")
    choice = ask("Выберите действие", "1", os.environ.get("WEBOS_ADMIN_ACTION") if non_interactive else None)
    if choice == "2":
        target_name = ask("Логин администратора", admins[0].username, os.environ.get("WEBOS_ADMIN_LOGIN") if non_interactive else None)
        password = prompt_password(os.environ.get("WEBOS_ADMIN_PASSWORD") if non_interactive else None)
        with app.app_context():
            from app.models import User

            target = db.session.scalar(db.select(User).where(User.username == target_name, User.role == "admin"))
            if target is None:
                raise InstallError(f"Администратор «{target_name}» не найден")
            target.set_password(password)
            target.is_blocked = False
            target.reset_login_attempts()
            db.session.execute(db.delete(AuthSession).where(AuthSession.user_id == target.id))
            db.session.commit()
        say(f"Пароль администратора «{target_name}» сброшен")
    elif choice == "3":
        create_admin(app, non_interactive)
    else:
        say("Создание администратора пропущено", ok=None)


def main() -> int:
    non_interactive = "--non-interactive" in sys.argv
    rollback = Rollback()
    setup_logging()
    print("=== Установка WebOS-10 ===")
    try:
        check_python()
        ensure_venv(rollback)
        install_dependencies()

        port_default = "5000"
        port_raw = ask("Порт приложения", port_default, os.environ.get("WEBOS_PORT") if non_interactive else None)
        try:
            port = int(port_raw)
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise InstallError("Порт должен быть числом от 1 до 65535")

        prepare_directories(rollback)
        write_env(rollback, port, "127.0.0.1")
        # Перечитываем .env для текущего процесса.
        from dotenv import load_dotenv

        load_dotenv(ENV_FILE, override=True)

        app, admins = load_app(rollback)
        say("База данных инициализирована")

        if admins:
            reset_admin(app, admins, non_interactive)
        else:
            create_admin(app, non_interactive)

        host = os.environ.get("HOST", "127.0.0.1")
        print("Установка завершена!")
        print(f"Запуск: python run.py → http://{host}:{port}")
        print("Напоминание: смените пароль администратора при первом входе (Настройки → Учётная запись).")
        log.info("Установка завершена успешно")
        return 0
    except (InstallError, subprocess.CalledProcessError) as exc:
        print(f"\n[✘] Ошибка установки: {exc}")
        print("Частично созданные данные удалены. Подробности — в install.log.")
        log.error("Ошибка установки: %s", exc)
        rollback.run()
        return 1
    except KeyboardInterrupt:
        print("\nУстановка прервана пользователем. Откат…")
        log.warning("Установка прервана пользователем")
        rollback.run()
        return 130
    except Exception as exc:  # непредвиденная ошибка — тоже откатываем
        print(f"\n[✘] Непредвиденная ошибка: {exc}")
        print("Частично созданные данные удалены. Подробности — в install.log.")
        log.exception("Непредвиденная ошибка установки")
        rollback.run()
        return 1


if __name__ == "__main__":
    sys.exit(main())
