from django.conf import settings
from django.db import models
from django.core.validators import (
    RegexValidator,
    URLValidator,
    MinValueValidator,
    MaxValueValidator,
)


def private_upload(instance, filename):
    import uuid
    from pathlib import Path

    suffix = Path(filename).suffix.lower()[:12]
    return f"uploads/{uuid.uuid4().hex}{suffix}"


class SystemConfig(models.Model):
    name = models.CharField("Название системы", max_length=80, default="Orbit OS")
    installed_at = models.DateTimeField(auto_now_add=True)
    tagline = models.CharField(
        "Описание системы", max_length=160, default="Меньше шума. Больше возможностей."
    )
    registration_open = models.BooleanField("Разрешить регистрацию", default=True)
    active_theme = models.ForeignKey(
        "Theme",
        verbose_name="Основная тема",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    storage_limit_mb = models.PositiveIntegerField(
        "Хранилище на пользователя, МБ",
        default=100,
        validators=[MinValueValidator(1), MaxValueValidator(100000)],
    )
    upload_limit_mb = models.PositiveIntegerField(
        "Один файл, МБ",
        default=20,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
    )

    class Meta:
        permissions = [
            ("backup_system", "Создание резервных копий"),
            ("restore_system", "Восстановление системы"),
        ]
        verbose_name = "Конфигурация системы"
        verbose_name_plural = "Конфигурация системы"

    def __str__(self):
        return self.name


class Document(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField("Название", max_length=150)
    content = models.TextField("Содержимое", blank=True)
    folder = models.CharField("Папка", max_length=240, default="Документы")
    blob = models.FileField(upload_to=private_upload, blank=True)
    media_type = models.CharField(max_length=100, default="text/plain")
    byte_size = models.PositiveBigIntegerField(default=0)
    deleted_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Файл"
        verbose_name_plural = "Файлы"

    def save(self, *args, **kwargs):
        if not self.blob:
            self.byte_size = len(self.content.encode("utf-8"))
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Note(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField("Заголовок", max_length=150, default="Новая заметка")
    content = models.TextField("Текст", blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    deleted_at = models.DateTimeField(null=True, blank=True)
    byte_size = models.PositiveBigIntegerField(default=0)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Заметка"
        verbose_name_plural = "Заметки"

    def save(self, *args, **kwargs):
        self.byte_size = len(self.content.encode("utf-8"))
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Preference(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    wallpaper = models.CharField(max_length=50, default="", blank=True)
    display_name = models.CharField(max_length=80, blank=True)

    theme_mode = models.CharField(max_length=10, default="light")
    accent = models.CharField(
        max_length=7,
        default="#9876bd",
        validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$")],
    )
    custom_wallpaper = models.ImageField(upload_to=private_upload, blank=True)
    pinned_apps = models.JSONField(default=list, blank=True)
    workspace = models.JSONField(default=list, blank=True)
    icon_positions = models.JSONField(default=dict, blank=True)
    storage_limit_mb = models.PositiveIntegerField(
        "Личная квота, МБ",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(100000)],
    )
    upload_limit_mb = models.PositiveIntegerField(
        "Лимит файла, МБ",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
    )
    email_verified = models.BooleanField("Почта подтверждена", default=False)

    def __str__(self):
        return str(self.owner)


class Plugin(models.Model):
    slug = models.SlugField("Код", unique=True)
    name = models.CharField("Название", max_length=80)
    description = models.TextField("Описание")
    version = models.CharField("Версия", max_length=20, default="1.0")
    enabled = models.BooleanField("Включён", default=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "Плагин"
        verbose_name_plural = "Плагины"

    def __str__(self):
        return self.name


class Theme(models.Model):
    color_validator = RegexValidator(
        r"^#[0-9a-fA-F]{6}$", "Укажите цвет в формате #RRGGBB."
    )
    slug = models.SlugField("Код", unique=True)
    name = models.CharField("Название", max_length=80)
    description = models.CharField("Описание", max_length=200, blank=True)
    color_a = models.CharField(
        "Начальный цвет", max_length=7, validators=[color_validator]
    )
    color_b = models.CharField(
        "Средний цвет", max_length=7, validators=[color_validator]
    )
    color_c = models.CharField(
        "Конечный цвет", max_length=7, validators=[color_validator]
    )
    installed = models.BooleanField("Установлена", default=False)
    built_in = models.BooleanField("Встроенная", default=False)

    class Meta:
        ordering = ["pk"]
        verbose_name = "Тема"
        verbose_name_plural = "Темы"

    def __str__(self):
        return self.name


class StoreApp(models.Model):
    slug = models.SlugField("Код", unique=True)
    name = models.CharField("Название", max_length=80)
    description = models.TextField("Описание")
    category = models.CharField("Категория", max_length=50)
    version = models.CharField("Версия", max_length=20, default="1.0")
    installed = models.BooleanField("Установлено", default=False)

    kind = models.CharField(
        "Тип",
        max_length=10,
        choices=[
            ("builtin", "Встроенное"),
            ("link", "Внешнее HTTPS-приложение"),
            ("python", "Python-приложение (.py)"),
        ],
        default="builtin",
    )
    launch_url = models.URLField(
        "Адрес приложения",
        max_length=1000,
        blank=True,
        validators=[URLValidator(schemes=["https"])],
    )
    screenshot_url = models.URLField(
        "Скриншот (HTTPS)",
        max_length=1000,
        blank=True,
        validators=[URLValidator(schemes=["https"])],
    )
    changelog = models.TextField("Что нового", blank=True)
    listed = models.BooleanField("Опубликовано в магазине", default=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "Приложение магазина"
        verbose_name_plural = "Магазин приложений"

    def __str__(self):
        return self.name


class PythonApplication(models.Model):
    app = models.OneToOneField(
        StoreApp, on_delete=models.CASCADE, related_name="python_application"
    )
    source = models.TextField("Исходный код Python")
    enabled = models.BooleanField("Разрешено выполнение", default=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Python-приложение"
        verbose_name_plural = "Python-приложения"


class PythonAppState(models.Model):
    app = models.ForeignKey(StoreApp, on_delete=models.CASCADE)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    value = models.JSONField(default=dict)
    byte_size = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["app", "owner"], name="unique_python_app_owner"
            )
        ]


class News(models.Model):
    title = models.CharField("Заголовок", max_length=160)
    content = models.TextField("Текст новости")
    is_published = models.BooleanField("Опубликовано", default=False)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Новость"
        verbose_name_plural = "Новости"

    def __str__(self):
        return self.title


class Folder(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    path = models.CharField("Путь", max_length=240)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "path"], name="unique_owner_folder"
            )
        ]
        ordering = ["path"]


class DocumentVersion(models.Model):
    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="versions"
    )
    name = models.CharField(max_length=150)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]


class ShareLink(models.Model):
    import uuid

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="share_links"
    )
    expires_at = models.DateTimeField("Действует до")


class UserApp(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    app = models.ForeignKey(StoreApp, on_delete=models.CASCADE)
    installed = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "app"], name="unique_user_app")
        ]


class CalendarEntry(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField("Название", max_length=160)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField("Дата")
    is_task = models.BooleanField("Задача", default=False)
    completed = models.BooleanField(default=False)
    reminder_at = models.DateTimeField(null=True, blank=True)
    reminder_sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["starts_at"]


class Bookmark(models.Model):
    from django.core.validators import URLValidator

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=150)
    url = models.URLField(
        max_length=1000, validators=[URLValidator(schemes=["http", "https"])]
    )
    category = models.CharField(max_length=80, default="Избранное")

    class Meta:
        ordering = ["category", "title"]


class ChatMessage(models.Model):
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages"
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_messages",
    )
    content = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]


class AuditEvent(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    action = models.CharField("Действие", max_length=80)
    detail = models.CharField("Подробности", max_length=250, blank=True)
    created_at = models.DateTimeField("Дата", auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
        verbose_name = "Событие"
        verbose_name_plural = "Журнал действий"


class AuthThrottle(models.Model):
    key = models.CharField(max_length=64, unique=True)
    count = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField()


class RecoveryCode(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    code_hash = models.CharField(max_length=128)
