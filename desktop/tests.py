import json
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from .models import Document, Note, Preference, SystemConfig


class DesktopTests(TestCase):
    def test_desktop_and_static_templates(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Orbit OS')
        self.assertContains(response, 'csrfmiddlewaretoken')
        self.assertEqual(self.client.get('/login/').status_code, 200)
        self.assertEqual(self.client.get('/install/').status_code, 200)

    def test_guest_state_and_write_denied(self):
        self.assertEqual(self.client.get('/api/state/').json(), {'authenticated': False, 'installed': False})
        for url in ['/api/files/', '/api/notes/']:
            self.assertEqual(self.client.post(url, '{}', content_type='application/json').status_code, 401)

    def test_csrf_enforced(self):
        client = Client(enforce_csrf_checks=True)
        user = get_user_model().objects.create_user('test', password='MySafePass!4178')
        client.force_login(user)
        self.assertEqual(client.post('/api/files/', '{}', content_type='application/json').status_code, 403)
        client.get('/')
        response = client.post('/api/files/', json.dumps({'name': 'Test.txt'}), content_type='application/json',
                               HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 201)


class InstallationTests(TestCase):
    def payload(self, **kwargs):
        return dict(username='captain', password='OrbitRocket!9842', confirm_password='OrbitRocket!9842',
                    email='captain@example.com', display_name='Капитан', system_name='Моя орбита', **kwargs)

    def test_install_creates_admin_and_signs_in(self):
        response = self.client.post('/install/', self.payload())
        self.assertRedirects(response, '/')
        user = get_user_model().objects.get(username='captain')
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password('OrbitRocket!9842'))
        self.assertEqual(SystemConfig.objects.get().name, 'Моя орбита')
        self.assertEqual(Document.objects.filter(owner=user).count(), 1)
        self.assertEqual(Note.objects.filter(owner=user).count(), 1)
        self.assertEqual(Preference.objects.get(owner=user).display_name, 'Капитан')
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        self.assertTrue(self.client.get('/api/state/').json()['authenticated'])

    def test_installer_cannot_run_twice(self):
        self.client.post('/install/', self.payload())
        self.client.logout()
        self.assertRedirects(self.client.get('/install/'), '/login/')
        self.assertRedirects(self.client.post('/install/', self.payload()), '/login/')
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_weak_password_rejected_without_partial_install(self):
        data = self.payload()
        data.update(password='123', confirm_password='123')
        response = self.client.post('/install/', data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['errors'])
        self.assertFalse(SystemConfig.objects.exists())
        self.assertFalse(get_user_model().objects.exists())

    def test_password_mismatch(self):
        data = self.payload()
        data['confirm_password'] = 'OtherPassword!'
        response = self.client.post('/install/', data)
        self.assertContains(response, 'Пароли не совпадают.')
        self.assertFalse(SystemConfig.objects.exists())

    def test_invalid_username(self):
        data = self.payload()
        data['username'] = '<not a username>'
        response = self.client.post('/install/', data)
        self.assertTrue(response.context['errors'])
        self.assertFalse(SystemConfig.objects.exists())


class PersonalDataTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('one', password='SafePassword!5714')
        self.other = get_user_model().objects.create_user('two', password='SafePassword!5714')
        self.client.force_login(self.user)
        self.file = Document.objects.create(owner=self.user, name='private.txt', content='secret')
        self.other_file = Document.objects.create(owner=self.other, name='other.txt', content='not yours')
        self.note = Note.objects.create(owner=self.user, title='Idea', content='text')
        self.other_note = Note.objects.create(owner=self.other, title='Private', content='not yours')

    def send(self, method, url, data):
        return getattr(self.client, method)(url, json.dumps(data), content_type='application/json')

    def test_state_contains_only_own_data(self):
        data = self.client.get('/api/state/').json()
        self.assertEqual([f['id'] for f in data['files']], [self.file.pk])
        self.assertEqual([n['id'] for n in data['notes']], [self.note.pk])
        self.assertFalse(data['is_staff'])

    def test_files_crud(self):
        response = self.send('post', '/api/files/', {'name': 'new.txt', 'folder': 'Проекты', 'content': 'Привет'})
        self.assertEqual(response.status_code, 201)
        pk = response.json()['id']
        self.assertEqual(self.send('patch', f'/api/files/{pk}/', {'content': 'Обновлено'}).status_code, 200)
        self.assertEqual(Document.objects.get(pk=pk).content, 'Обновлено')
        self.assertEqual(self.client.delete(f'/api/files/{pk}/').status_code, 200)
        self.assertFalse(Document.objects.filter(pk=pk).exists())

    def test_notes_crud(self):
        response = self.send('post', '/api/notes/', {'title': 'Новая', 'content': 'Идея'})
        self.assertEqual(response.status_code, 201)
        pk = response.json()['id']
        self.send('patch', f'/api/notes/{pk}/', {'title': 'Обновлено', 'content': 'Другой текст'})
        self.assertEqual(Note.objects.get(pk=pk).title, 'Обновлено')
        self.assertEqual(self.client.delete(f'/api/notes/{pk}/').status_code, 200)
        self.assertFalse(Note.objects.filter(pk=pk).exists())

    def test_cannot_modify_other_users_data(self):
        for url in [f'/api/files/{self.other_file.pk}/', f'/api/notes/{self.other_note.pk}/']:
            self.assertEqual(self.send('patch', url, {'content': 'attack'}).status_code, 404)
            self.assertEqual(self.client.delete(url).status_code, 404)
        self.other_file.refresh_from_db()
        self.assertEqual(self.other_file.content, 'not yours')

    def test_invalid_json(self):
        for content in ['{invalid', '[]', 'null']:
            response = self.client.post('/api/files/', content, content_type='application/json')
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.send('post', '/api/files/', {'name': '  '}).status_code, 400)

    def test_settings_are_persistent_and_validated(self):
        self.assertEqual(self.send('patch', '/api/settings/', {'wallpaper': 'ocean', 'display_name': 'Друг'}).status_code, 200)
        pref = Preference.objects.get(owner=self.user)
        self.assertEqual(pref.wallpaper, 'ocean')
        self.assertEqual(pref.display_name, 'Друг')
        self.send('patch', '/api/settings/', {'wallpaper': 'not-a-wallpaper'})
        pref.refresh_from_db()
        self.assertEqual(pref.wallpaper, 'ocean')

    def test_non_staff_cannot_access_admin(self):
        self.assertRedirects(self.client.get('/admin/'), '/admin/login/?next=/admin/')

    def test_wrong_methods(self):
        self.assertEqual(self.client.get('/api/files/').status_code, 405)
        self.assertEqual(self.client.post('/api/state/').status_code, 405)
        self.assertEqual(self.client.get('/api/settings/').status_code, 405)
