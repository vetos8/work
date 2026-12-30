"""Authentication uses Django and django-otp; no custom password or OTP algorithms."""

import base64
import hashlib
import io
import secrets
import time
from smtplib import SMTPException
from datetime import timedelta
from urllib.parse import urlencode

import django_otp
import qrcode
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.views import LoginView
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from django_otp.plugins.otp_totp.models import TOTPDevice

from .models import AuditEvent, AuthThrottle, Preference, RecoveryCode


def audit(user, action, detail=""):
    AuditEvent.objects.create(
        actor=user if user and user.is_authenticated else None,
        action=action,
        detail=str(detail)[:250],
    )


def allow_attempt(request, scope, limit=20, seconds=600):
    key = hashlib.sha256(
        f'{scope}:{request.META.get("REMOTE_ADDR", "unknown")}'.encode()
    ).hexdigest()
    now = timezone.now()
    with transaction.atomic():
        row, _ = AuthThrottle.objects.select_for_update().get_or_create(
            key=key, defaults={"started_at": now}
        )
        if row.started_at < now - timedelta(seconds=seconds):
            row.started_at, row.count = now, 0
        row.count += 1
        row.save(update_fields=["count", "started_at"])
        return row.count <= limit


class AuthRateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        sensitive = (
            request.path
            in [
                "/login/",
                "/admin/login/",
                "/register/",
                "/install/",
                "/auth/otp/",
                "/password-reset/",
                "/account/email/send/",
                "/account/security/",
            ]
            or request.path.startswith("/reset/")
            or (
                request.path.startswith("/admin/store/python/")
                and (
                    request.path.endswith("/action/")
                    or request.path.endswith("/upload/")
                )
            )
        )
        if (
            request.method == "POST"
            and sensitive
            and not allow_attempt(
                request,
                "auth:"
                + (
                    "python-admin"
                    if request.path.startswith("/admin/store/python/")
                    else (
                        "login"
                        if request.path in ["/login/", "/admin/login/"]
                        else (
                            "reset"
                            if request.path.startswith("/reset/")
                            else request.path
                        )
                    )
                ),
                settings.ORBIT_AUTH_LIMIT,
            )
        ):
            response = render(
                request,
                "desktop/auth_message.html",
                {
                    "title": "Небольшая пауза",
                    "message": "Слишком много попыток. Повторите через 10 минут.",
                },
                status=429,
            )
            response["Retry-After"] = "600"
            return response
        return self.get_response(request)


class TwoFactorGateMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.user.is_authenticated
            and not request.user.is_verified()
            and TOTPDevice.objects.filter(user=request.user, confirmed=True).exists()
        ):
            logout(request)
            if request.path.startswith("/api/"):
                return JsonResponse(
                    {"error": "Войдите заново с двухфакторной проверкой."}, status=401
                )
            return redirect(
                reverse("login") + "?" + urlencode({"next": request.get_full_path()})
            )
        return self.get_response(request)


class OrbitLoginView(LoginView):
    template_name = "desktop/login.html"
    require_staff = False

    def form_valid(self, form):
        user = form.get_user()
        if self.require_staff and not user.is_staff:
            form.add_error(None, "Для входа в панель нужны права сотрудника.")
            return self.form_invalid(form)
        target = self.get_success_url()
        if TOTPDevice.objects.filter(user=user, confirmed=True).exists():
            logout(self.request)
            self.request.session["pending_otp"] = {
                "uid": user.pk,
                "at": time.time(),
                "next": target,
            }
            self.request.session.cycle_key()
            return redirect("otp_challenge")
        response = super().form_valid(form)
        audit(user, "login", "Вход по паролю")
        return response


class TokenForm(forms.Form):
    token = forms.CharField(
        label="Код приложения или резервный код",
        max_length=40,
        widget=forms.TextInput(
            attrs={"class": "field", "autocomplete": "one-time-code", "autofocus": True}
        ),
    )


def verify_factor(user, token):
    token = token.strip().replace(" ", "")
    with transaction.atomic():
        for device in TOTPDevice.objects.select_for_update().filter(
            user=user, confirmed=True
        ):
            if token.isdecimal() and device.verify_token(token):
                return device
        for code in RecoveryCode.objects.select_for_update().filter(owner=user):
            if check_password(token, code.code_hash):
                code.delete()
                return TOTPDevice.objects.filter(user=user, confirmed=True).first()
    return None


@never_cache
@require_http_methods(["GET", "POST"])
def otp_challenge(request):
    pending = request.session.get("pending_otp", {})
    if not pending or time.time() - pending.get("at", 0) > 300:
        request.session.pop("pending_otp", None)
        return redirect("login")
    user = (
        get_user_model().objects.filter(pk=pending.get("uid"), is_active=True).first()
    )
    if user is None:
        return redirect("login")
    form = TokenForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        device = verify_factor(user, form.cleaned_data["token"])
        if device:
            request.session.pop("pending_otp", None)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            django_otp.login(request, device)
            audit(user, "login_2fa", "Двухфакторный вход")
            return redirect(pending.get("next") or "/")
        form.add_error(
            "token",
            "Код неверен, уже использован или временно заблокирован. Попробуйте чуть позже.",
        )
    return render(request, "desktop/otp.html", {"form": form})


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def account_security(request):
    confirmed = TOTPDevice.objects.filter(user=request.user, confirmed=True).exists()
    raw_codes = []
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "email":
            from django.core.validators import validate_email
            from django.core.exceptions import ValidationError

            address = request.POST.get("email", "").strip()
            try:
                validate_email(address)
                if not request.user.check_password(request.POST.get("password", "")):
                    raise ValidationError("Неверный пароль.")
                if (
                    get_user_model()
                    .objects.filter(email__iexact=address)
                    .exclude(pk=request.user.pk)
                    .exists()
                ):
                    raise ValidationError("Этот адрес уже используется.")
                request.user.email = address
                request.user.save(update_fields=["email"])
                Preference.objects.filter(owner=request.user).update(
                    email_verified=False
                )
                audit(request.user, "email_changed")
                messages.success(request, "Адрес изменён. Теперь подтвердите его.")
                return redirect("account_security")
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
        elif action == "begin":
            if confirmed or not request.user.check_password(
                request.POST.get("password", "")
            ):
                messages.error(
                    request,
                    "Проверьте пароль. Двухфакторная защита могла быть уже включена.",
                )
            else:
                request.session["otp_setup_at"] = time.time()
                TOTPDevice.objects.filter(user=request.user, confirmed=False).delete()
                TOTPDevice.objects.create(
                    user=request.user, name="Orbit", confirmed=False
                )
        elif action == "confirm":
            device = TOTPDevice.objects.filter(
                user=request.user, confirmed=False
            ).first()
            recent = time.time() - request.session.get("otp_setup_at", 0) <= 300
            if device and recent and device.verify_token(request.POST.get("token", "")):
                device.confirmed = True
                device.save(update_fields=["confirmed"])
                django_otp.login(request, device)
                request.session.pop("otp_setup_at", None)
                confirmed = True
                RecoveryCode.objects.filter(owner=request.user).delete()
                raw_codes = [secrets.token_hex(6) for _ in range(8)]
                RecoveryCode.objects.bulk_create(
                    [
                        RecoveryCode(owner=request.user, code_hash=make_password(code))
                        for code in raw_codes
                    ]
                )
                audit(request.user, "2fa_enabled")
                messages.success(
                    request,
                    "Двухфакторный вход включён. Сохраните резервные коды: они показываются только сейчас.",
                )
            else:
                messages.error(
                    request,
                    "Код не подошёл или прошло более 5 минут. Начните настройку заново.",
                )
        elif action == "disable":
            if request.user.check_password(
                request.POST.get("password", "")
            ) and verify_factor(request.user, request.POST.get("token", "")):
                TOTPDevice.objects.filter(user=request.user).delete()
                RecoveryCode.objects.filter(owner=request.user).delete()
                request.session.pop("otp_device_id", None)
                audit(request.user, "2fa_disabled")
                return redirect("account_security")
            messages.error(request, "Нужны верный пароль и код второго фактора.")
    device = TOTPDevice.objects.filter(user=request.user, confirmed=False).first()
    qr, setup_uri = "", ""
    if (
        device
        and not confirmed
        and time.time() - request.session.get("otp_setup_at", 0) <= 300
    ):
        setup_uri = device.config_url
        output = io.BytesIO()
        qrcode.make(setup_uri).save(output, format="PNG")
        qr = base64.b64encode(output.getvalue()).decode()
    pref, _ = Preference.objects.get_or_create(owner=request.user)
    return render(
        request,
        "desktop/security.html",
        {
            "confirmed": confirmed,
            "qr": qr,
            "setup_uri": setup_uri,
            "recovery_codes": raw_codes,
            "pref": pref,
            "recovery_count": RecoveryCode.objects.filter(owner=request.user).count(),
        },
    )


@login_required
@require_POST
def send_verification(request):
    if not request.user.email:
        messages.error(
            request,
            "Укажите почтовый адрес в разделе безопасности аккаунта.",
        )
        return redirect("account_security")
    token = signing.dumps(
        {"uid": request.user.pk, "email": request.user.email}, salt="orbit-email"
    )
    url = request.build_absolute_uri(reverse("verify_email", args=[token]))
    try:
        send_mail(
            "Orbit OS — подтверждение почты",
            f"Подтвердите адрес по ссылке (24 часа):\n{url}",
            settings.DEFAULT_FROM_EMAIL,
            [request.user.email],
        )
        messages.success(
            request,
            "Письмо передано почтовому сервису. В режиме разработки ссылка выводится в консоль сервера.",
        )
    except (OSError, SMTPException) as exc:
        # Do not expose credentials, SMTP responses, or token URLs in the browser.
        import logging

        logging.getLogger(__name__).warning(
            "Verification email backend failed: %s", type(exc).__name__
        )
        messages.error(
            request,
            "Не удалось отправить письмо. Обратитесь к администратору почтового сервиса.",
        )
    return redirect("account_security")


@never_cache
@require_http_methods(["GET"])
def verify_email(request, token):
    try:
        data = signing.loads(token, salt="orbit-email", max_age=86400)
        user = get_user_model().objects.get(
            pk=data["uid"], email=data["email"], is_active=True
        )
        pref, _ = Preference.objects.get_or_create(owner=user)
        pref.email_verified = True
        pref.save(update_fields=["email_verified"])
        audit(user, "email_verified")
        message = "Адрес подтверждён. Теперь можно вернуться на рабочий стол."
    except (signing.BadSignature, get_user_model().DoesNotExist, KeyError, TypeError):
        return render(
            request,
            "desktop/auth_message.html",
            {
                "title": "Ссылка недействительна",
                "message": "Запросите новое письмо: срок ссылки истёк или адрес изменился.",
            },
            status=400,
        )
    return render(
        request,
        "desktop/auth_message.html",
        {"title": "Почта подтверждена", "message": message},
    )
