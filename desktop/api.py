import json
from functools import wraps
from django.core.exceptions import ValidationError
from django.db import OperationalError
from django.http import JsonResponse


def api(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в систему."}, status=401)
        try:
            request.payload = (
                request.POST.dict()
                if request.content_type == "multipart/form-data"
                else json.loads(request.body or "{}")
            )
            if not isinstance(request.payload, dict):
                raise ValueError()
            return view(request, *args, **kwargs)
        except ValidationError as exc:
            return JsonResponse({"error": " ".join(exc.messages)}, status=400)
        except (ValueError, TypeError):
            return JsonResponse({"error": "Некорректные данные."}, status=400)
        except OperationalError:
            return JsonResponse(
                {
                    "error": "Хранилище занято. Повторите сохранение через несколько секунд."
                },
                status=503,
            )

    return wrapped
