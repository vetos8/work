from django.db import migrations


def seed_catalog(apps, schema_editor):
    Plugin = apps.get_model('desktop', 'Plugin')
    Theme = apps.get_model('desktop', 'Theme')
    StoreApp = apps.get_model('desktop', 'StoreApp')
    Config = apps.get_model('desktop', 'SystemConfig')
    for slug, name, description in [
        ('notes', 'Заметки', 'Личные заметки с редактором и сохранением в учётной записи.'),
        ('terminal', 'Терминал', 'Безопасная консоль с ограниченным набором команд. Без доступа к оболочке сервера.'),
        ('monitor', 'Монитор системы', 'Обзор личного хранилища, заметок и состояния рабочего пространства.'),
    ]:
        Plugin.objects.get_or_create(slug=slug, defaults={'name': name, 'description': description})
    for slug, name, description, colors, built_in in [
        ('aurora', 'Лавандовый туман', 'Мягкий свет и своя орбита.', ['#181e37', '#625270', '#b4a0ae'], True),
        ('ocean', 'Тихий океан', 'Глубина, спокойствие и новые идеи.', ['#142d3d', '#3d666a', '#8daca7'], True),
        ('sunset', 'Тёплый закат', 'Для тех, кто любит тёплые вечера.', ['#392a3c', '#8d5964', '#d0a08c'], True),
        ('forest', 'Лесная тишина', 'Природные оттенки зелёного.', ['#152b27', '#496753', '#a8b69a'], False),
        ('midnight', 'После полуночи', 'Насыщенный синий и звёздное небо.', ['#111b37', '#344576', '#8798c4'], False),
        ('rose', 'Розовый кварц', 'Немного нежности в рабочем дне.', ['#38283b', '#8b617e', '#d4abc1'], False),
    ]:
        Theme.objects.get_or_create(slug=slug, defaults={
            'name': name, 'description': description, 'color_a': colors[0],
            'color_b': colors[1], 'color_c': colors[2], 'installed': built_in, 'built_in': built_in,
        })
    Config.objects.filter(active_theme__isnull=True).update(active_theme=Theme.objects.get(slug='aurora'))
    for slug, name, description, category in [
        ('calculator', 'Калькулятор', 'Быстрые вычисления без лишних вкладок. Четыре арифметических действия, смена знака и очистка результата.', 'Инструменты'),
        ('focus', 'Фокус', 'Таймер на 25 минут для одной важной задачи. Работает, пока открыт рабочий стол.', 'Продуктивность'),
        ('news', 'Новости', 'Объявления и обновления вашего пространства. Публикациями управляет администратор.', 'Общение'),
    ]:
        StoreApp.objects.get_or_create(slug=slug, defaults={
            'name': name, 'description': description, 'category': category,
        })


class Migration(migrations.Migration):
    dependencies = [('desktop', '0002_news_plugin_storeapp_theme_and_more')]
    operations = [migrations.RunPython(seed_catalog, migrations.RunPython.noop)]
