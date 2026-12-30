from django.db import migrations


def seed(apps, schema_editor):
    Document = apps.get_model('desktop','Document')
    Note = apps.get_model('desktop','Note')
    Folder = apps.get_model('desktop','Folder')
    StoreApp = apps.get_model('desktop','StoreApp')
    Group = apps.get_model('auth','Group')
    Permission = apps.get_model('auth','Permission')
    ContentType = apps.get_model('contenttypes','ContentType')
    for doc in Document.objects.all().iterator():
        Document.objects.filter(pk=doc.pk).update(byte_size=len(doc.content.encode('utf-8')))
        parts=doc.folder.split('/')
        for i in range(1,len(parts)+1):
            Folder.objects.get_or_create(owner_id=doc.owner_id,path='/'.join(parts[:i]))
    for note in Note.objects.all().iterator():
        Note.objects.filter(pk=note.pk).update(byte_size=len(note.content.encode('utf-8')))
    for slug,name,description in [
        ('calendar','Календарь и задачи','События, дела и напоминания в открытой вкладке.'),
        ('markdown','Markdown','Заметки с форматированием, предпросмотром и автосохранением.'),
        ('gallery','Галерея','Все загруженные фотографии в одном месте.'),
        ('player','Медиаплеер','Слушайте и смотрите личные аудио и видео.'),
        ('chat','Чат','Личные сообщения между пользователями вашего сервера.'),
        ('bookmarks','Закладки','Сохраняйте ссылки, распределяйте по папкам и находите нужное.'),
    ]:
        StoreApp.objects.get_or_create(slug=slug,defaults={'name':name,'description':description,'category':'Orbit Essentials','version':'2.0','changelog':'Первая версия модуля.'})
    Group.objects.get_or_create(name='Пользователь')
    editors,_=Group.objects.get_or_create(name='Редактор новостей')
    ct,_=ContentType.objects.get_or_create(app_label='desktop',model='news')
    for action in ['view','add','change','delete']:
        permission,_=Permission.objects.get_or_create(content_type=ct,codename=f'{action}_news',defaults={'name':f'Can {action} news'})
        editors.permissions.add(permission)


class Migration(migrations.Migration):
    dependencies=[('desktop','0004_auththrottle_alter_systemconfig_options_and_more'),('auth','0012_alter_user_first_name_max_length')]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
