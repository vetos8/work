#!/usr/bin/env python3
"""Запуск WebOS-10 в режиме разработки.

Для продакшн-развёртывания используйте gunicorn:
    gunicorn -w 4 -b 0.0.0.0:5000 "app:create_app()"
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.config import Config  # noqa: E402

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("HOST", Config.HOST)
    port = int(os.environ.get("PORT", Config.PORT))
    print(f"WebOS-10 запущена: http://{host}:{port}")
    app.run(host=host, port=port, debug=Config.FLASK_DEBUG, use_reloader=False)
