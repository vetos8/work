#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
printf '\n  Orbit OS · подготовка окружения\n\n'
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py check
printf '\n  Готово! Запустите:\n\n  .venv/bin/python manage.py runserver 0.0.0.0:8000\n\n  Откройте http://localhost:8000/install/ и создайте администратора.\n  Не публикуйте сервер до завершения настройки.\n\n'
