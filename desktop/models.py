from django.conf import settings
from django.db import models
from django.core.validators import RegexValidator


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

    class Meta:
        verbose_name = "Конфигурация системы"
        verbose_name_plural = "Конфигурация системы"

    def __str__(self):
        return self.name


class Document(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField("Название", max_length=150)
    content = models.TextField("Содержимое", blank=True)
    folder = models.CharField("Папка", max_length=80, default="Документы")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Файл"
        verbose_name_plural = "Файлы"

    def __str__(self):
        return self.name


class Note(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField("Заголовок", max_length=150, default="Новая заметка")
    content = models.TextField("Текст", blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Заметка"
        verbose_name_plural = "Заметки"

    def __str__(self):
        return self.title


class Preference(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    wallpaper = models.CharField(max_length=50, default="", blank=True)
    display_name = models.CharField(max_length=80, blank=True)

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

    class Meta:
        ordering = ["pk"]
        verbose_name = "Приложение магазина"
        verbose_name_plural = "Магазин приложений"

    def __str__(self):
        return self.name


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
