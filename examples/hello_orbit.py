"""Example Orbit OS application. Install through Admin → Store → Install .py.

Python runs on the server, never in the browser. Only install source you trust.
Dependencies: Django and Orbit OS, already installed. No pip install needed.
"""

from django.shortcuts import redirect
from django.utils.html import format_html

APP = {
    "api_version": 1,
    "slug": "py-hello-orbit",
    "name": "Привет, Orbit!",
    "description": "Пример Python-приложения: личный счётчик с сохранением данных.",
    "version": "1.0",
    "category": "Примеры Python",
    "changelog": "Первый выпуск. Индивидуальный счётчик и защищённая POST-форма.",
}


def view(request, app):
    data = app.load()
    count = int(data.get("count", 0))
    if request.method == "POST":
        count = 0 if request.POST.get("action") == "reset" else count + 1
        app.save({"count": count})
        return redirect(app.url)
    body = format_html(
        "<h1>Привет, {}!</h1>"
        "<p>Это настоящее приложение из одного .py-файла.</p>"
        '<div class="counter">{}</div>'
        '<form method="post" action="{}">{}'
        '<button name="action" value="increment">Добавить +1</button> '
        '<button name="action" value="reset">Сбросить</button></form>'
        "<p>Значение сохраняется отдельно для вашей учётной записи.</p>",
        request.user.username,
        count,
        app.url,
        app.csrf_input(),
    )
    return app.page(APP["name"], body)
