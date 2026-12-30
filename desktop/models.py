from django.conf import settings
from django.db import models


class SystemConfig(models.Model):
    name = models.CharField('Название системы', max_length=80, default='Orbit OS')
    installed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Конфигурация системы'
        verbose_name_plural = 'Конфигурация системы'

    def __str__(self):
        return self.name


class Document(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField('Название', max_length=150)
    content = models.TextField('Содержимое', blank=True)
    folder = models.CharField('Папка', max_length=80, default='Документы')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'Файл'
        verbose_name_plural = 'Файлы'

    def __str__(self):
        return self.name


class Note(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField('Заголовок', max_length=150, default='Новая заметка')
    content = models.TextField('Текст', blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'Заметка'
        verbose_name_plural = 'Заметки'

    def __str__(self):
        return self.title


class Preference(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    wallpaper = models.CharField(max_length=30, default='aurora')
    display_name = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return str(self.owner)
