from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import Document, Note, Preference, SystemConfig, Theme
from .forms import RegistrationForm


@ensure_csrf_cookie
def desktop(request):
    return render(
        request, "desktop/index.html", {"installed": SystemConfig.objects.exists()}
    )


@require_http_methods(["GET", "POST"])
def install(request):
    if SystemConfig.objects.exists():
        messages.info(
            request, "Система уже установлена. Войдите в свою учётную запись."
        )
        return redirect("login")
    errors = []
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        email = request.POST.get("email", "").strip()
        system_name = (
            request.POST.get("system_name", "Orbit OS").strip()[:80] or "Orbit OS"
        )
        User = get_user_model()
        user = User(username=username, email=email)
        try:
            user.full_clean(exclude=["password", "last_login", "date_joined"])
            validate_password(password, user)
            if not username:
                raise ValidationError("Укажите имя пользователя.")
            if password != request.POST.get("confirm_password"):
                raise ValidationError("Пароли не совпадают.")
            with transaction.atomic():
                # A single fixed primary key also prevents simultaneous installations.
                SystemConfig.objects.create(
                    pk=1,
                    name=system_name,
                    active_theme=Theme.objects.filter(slug="aurora").first(),
                )
                user = User.objects.create_superuser(
                    username=username, email=email, password=password
                )
                Preference.objects.create(
                    owner=user,
                    display_name=request.POST.get("display_name", "").strip()[:80],
                )
                Document.objects.create(
                    owner=user,
                    name="Добро пожаловать.txt",
                    content="Это ваше личное пространство Orbit OS. Создавайте файлы, сохраняйте заметки и настраивайте рабочий стол.",
                )
                Note.objects.create(
                    owner=user,
                    title="Мои первые идеи",
                    content="Большие идеи начинаются с маленькой заметки.\n\nЧто вы хотите создать сегодня?",
                )
            login(request, user)
            from .security import audit

            audit(
                user,
                "account_created",
                "Установщик" if request.path == "/install/" else "Регистрация",
            )
            return redirect("desktop")
        except ValidationError as exc:
            errors = exc.messages
        except IntegrityError:
            if SystemConfig.objects.exists():
                return redirect("login")
            errors = [
                "Не удалось создать учётную запись. Проверьте логин и попробуйте снова."
            ]
    return render(request, "desktop/install.html", {"errors": errors})


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("desktop")
    config = SystemConfig.objects.first()
    if config is None:
        return redirect("install")
    if not config.registration_open:
        return render(
            request, "desktop/register.html", {"registration_closed": True}, status=403
        )
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
                from django.contrib.auth.models import Group

                role = Group.objects.filter(name="Пользователь").first()
                if role:
                    user.groups.add(role)
                Preference.objects.create(
                    owner=user, display_name=form.cleaned_data["display_name"]
                )
                Note.objects.create(
                    owner=user,
                    title="Мои первые идеи",
                    content="Здесь начинается ваша история.",
                )
            login(request, user)
            from .security import audit

            audit(
                user,
                "account_created",
                "Установщик" if request.path == "/install/" else "Регистрация",
            )
            return redirect("desktop")
        except IntegrityError:
            form.add_error("username", "Этот логин уже занят. Выберите другой.")
    return render(request, "desktop/register.html", {"form": form})
