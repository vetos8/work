from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import News, SystemConfig, Theme


class RegistrationForm(UserCreationForm):
    display_name = forms.CharField(label="Ваше имя", max_length=80, required=False)
    email = forms.EmailField(label="Электронная почта", required=False)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ["username", "display_name", "email", "password1", "password2"]
        labels = {"username": "Логин"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs["class"] = "field"
            field.widget.attrs["autocomplete"] = (
                "new-password"
                if name.startswith("password")
                else {"display_name": "name", "email": "email", "username": "username"}[
                    name
                ]
            )

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if email and get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Этот адрес уже используется.")
        return email


class SystemSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemConfig
        fields = [
            "name",
            "tagline",
            "registration_open",
            "active_theme",
            "storage_limit_mb",
            "upload_limit_mb",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["active_theme"].queryset = Theme.objects.filter(installed=True)


class NewsForm(forms.ModelForm):
    class Meta:
        model = News
        fields = ["title", "content", "is_published"]
        widgets = {"content": forms.Textarea(attrs={"rows": 12})}


class StoreAppForm(forms.ModelForm):
    class Meta:
        from .models import StoreApp

        model = StoreApp
        fields = [
            "slug",
            "name",
            "description",
            "category",
            "version",
            "kind",
            "launch_url",
            "screenshot_url",
            "changelog",
            "listed",
            "installed",
        ]
        help_texts = {
            "slug": "Для внешнего приложения начните код с ext-, например ext-myapp.",
            "installed": "Включить по умолчанию для всех. Пользователь может отменить установку лично.",
            "screenshot_url": "Необязательная HTTPS-ссылка на изображение. Браузер пользователя загрузит его с этого адреса.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields["kind"].initial = "link"
        else:
            self.fields["slug"].disabled = True
            self.fields["kind"].disabled = True

    def clean(self):
        data = super().clean()
        if not self.instance.pk and data.get("kind") != "link":
            raise forms.ValidationError(
                "Новые приложения добавляются как HTTPS-ссылки. Встроенные модули поставляются только с обновлениями проекта."
            )
        if data.get("kind") == "link":
            if not data.get("launch_url"):
                self.add_error("launch_url", "Укажите HTTPS-адрес приложения.")
            if not str(data.get("slug", "")).startswith("ext-"):
                self.add_error(
                    "slug", "Код внешнего приложения должен начинаться с ext-."
                )
        from urllib.parse import urlsplit

        for key in ["launch_url", "screenshot_url"]:
            if data.get(key):
                parsed = urlsplit(data[key])
                if parsed.scheme != "https" or parsed.username or parsed.password:
                    self.add_error(
                        key, "Нужна HTTPS-ссылка без логина и пароля в адресе."
                    )
        return data


class PythonAppUploadForm(forms.Form):
    file = forms.FileField(
        label="Приложение (.py)",
        widget=forms.ClearableFileInput(attrs={"accept": ".py"}),
        help_text="UTF-8, до 256 КБ. Один файл с APP и функцией view(request, app).",
    )
    replace_existing = forms.BooleanField(
        label="Обновить существующее Python-приложение с таким APP.slug", required=False
    )
    installed = forms.BooleanField(
        label="Установить по умолчанию для всех пользователей",
        required=False,
        initial=True,
    )
    trust_code = forms.BooleanField(
        label="Я проверил исходный код и доверяю ему. Файл сможет выполнять Python с полными правами сервера."
    )
    password = forms.CharField(
        label="Текущий пароль администратора",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        value = self.cleaned_data["password"]
        if not self.user.check_password(value):
            raise forms.ValidationError("Неверный пароль.")
        return value

    def clean_file(self):
        from .python_apps import parse_application

        upload = self.cleaned_data["file"]
        self.application_source, self.application_metadata = parse_application(upload)
        return upload


class PythonAppActionForm(forms.Form):
    action = forms.ChoiceField(
        choices=[
            ("enable", "Включить"),
            ("disable", "Отключить"),
            ("delete", "Удалить код и данные"),
        ]
    )
    password = forms.CharField(
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    confirm = forms.BooleanField()

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        value = self.cleaned_data["password"]
        if not self.user.check_password(value):
            raise forms.ValidationError("Неверный пароль.")
        return value
