import json
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from .models import Document, Note, Preference, SystemConfig


class DesktopTests(TestCase):
    def test_desktop_and_static_templates(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Orbit OS")
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertEqual(self.client.get("/login/").status_code, 200)
        self.assertEqual(self.client.get("/install/").status_code, 200)

    def test_desktop_shell_keeps_existing_theme_assets(self):
        response = self.client.get("/")
        for asset in ["style.css", "workspace.css", "shell.css", "shell.js"]:
            self.assertContains(response, "/static/desktop/" + asset)
        self.assertContains(response, 'aria-label="Пуск"')
        self.assertContains(response, 'id="start-all-apps"')
        self.assertContains(response, 'id="desktop-context"')
        self.assertContains(response, 'data-action="minimize"')
        self.assertContains(response, 'data-open="computer"')
        self.assertNotContains(response, "dock-wrap")
        self.assertEqual(response.content.count(b'id="launcher-apps"'), 1)

    def test_guest_state_and_write_denied(self):
        self.assertEqual(
            self.client.get("/api/state/").json(),
            {"authenticated": False, "installed": False},
        )
        for url in ["/api/files/", "/api/notes/"]:
            self.assertEqual(
                self.client.post(
                    url, "{}", content_type="application/json"
                ).status_code,
                401,
            )

    def test_csrf_enforced(self):
        client = Client(enforce_csrf_checks=True)
        user = get_user_model().objects.create_user("test", password="MySafePass!4178")
        client.force_login(user)
        self.assertEqual(
            client.post(
                "/api/files/", "{}", content_type="application/json"
            ).status_code,
            403,
        )
        client.get("/")
        response = client.post(
            "/api/files/",
            json.dumps({"name": "Test.txt"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )
        self.assertEqual(response.status_code, 201)


class InstallationTests(TestCase):
    def payload(self, **kwargs):
        return dict(
            username="captain",
            password="OrbitRocket!9842",
            confirm_password="OrbitRocket!9842",
            email="captain@example.com",
            display_name="Капитан",
            system_name="Моя орбита",
            **kwargs,
        )

    def test_install_creates_admin_and_signs_in(self):
        response = self.client.post("/install/", self.payload())
        self.assertRedirects(response, "/")
        user = get_user_model().objects.get(username="captain")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("OrbitRocket!9842"))
        self.assertEqual(SystemConfig.objects.get().name, "Моя орбита")
        self.assertEqual(Document.objects.filter(owner=user).count(), 1)
        self.assertEqual(Note.objects.filter(owner=user).count(), 1)
        self.assertEqual(Preference.objects.get(owner=user).display_name, "Капитан")
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertTrue(self.client.get("/api/state/").json()["authenticated"])

    def test_installer_cannot_run_twice(self):
        self.client.post("/install/", self.payload())
        self.client.logout()
        self.assertRedirects(self.client.get("/install/"), "/login/")
        self.assertRedirects(self.client.post("/install/", self.payload()), "/login/")
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_weak_password_rejected_without_partial_install(self):
        data = self.payload()
        data.update(password="123", confirm_password="123")
        response = self.client.post("/install/", data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["errors"])
        self.assertFalse(SystemConfig.objects.exists())
        self.assertFalse(get_user_model().objects.exists())

    def test_password_mismatch(self):
        data = self.payload()
        data["confirm_password"] = "OtherPassword!"
        response = self.client.post("/install/", data)
        self.assertContains(response, "Пароли не совпадают.")
        self.assertFalse(SystemConfig.objects.exists())

    def test_invalid_username(self):
        data = self.payload()
        data["username"] = "<not a username>"
        response = self.client.post("/install/", data)
        self.assertTrue(response.context["errors"])
        self.assertFalse(SystemConfig.objects.exists())


class PersonalDataTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "one", password="SafePassword!5714"
        )
        self.other = get_user_model().objects.create_user(
            "two", password="SafePassword!5714"
        )
        self.client.force_login(self.user)
        self.file = Document.objects.create(
            owner=self.user, name="private.txt", content="secret"
        )
        self.other_file = Document.objects.create(
            owner=self.other, name="other.txt", content="not yours"
        )
        self.note = Note.objects.create(owner=self.user, title="Idea", content="text")
        self.other_note = Note.objects.create(
            owner=self.other, title="Private", content="not yours"
        )

    def send(self, method, url, data):
        return getattr(self.client, method)(
            url, json.dumps(data), content_type="application/json"
        )

    def test_state_contains_only_own_data(self):
        data = self.client.get("/api/state/").json()
        self.assertEqual([f["id"] for f in data["files"]], [self.file.pk])
        self.assertEqual([n["id"] for n in data["notes"]], [self.note.pk])
        self.assertFalse(data["is_staff"])

    def test_files_crud(self):
        response = self.send(
            "post",
            "/api/files/",
            {"name": "new.txt", "folder": "Проекты", "content": "Привет"},
        )
        self.assertEqual(response.status_code, 201)
        pk = response.json()["id"]
        self.assertEqual(
            self.send(
                "patch", f"/api/files/{pk}/", {"content": "Обновлено"}
            ).status_code,
            200,
        )
        self.assertEqual(Document.objects.get(pk=pk).content, "Обновлено")
        self.assertEqual(self.client.delete(f"/api/files/{pk}/").status_code, 200)
        self.assertIsNotNone(Document.objects.get(pk=pk).deleted_at)

    def test_notes_crud(self):
        response = self.send(
            "post", "/api/notes/", {"title": "Новая", "content": "Идея"}
        )
        self.assertEqual(response.status_code, 201)
        pk = response.json()["id"]
        self.send(
            "patch",
            f"/api/notes/{pk}/",
            {"title": "Обновлено", "content": "Другой текст"},
        )
        self.assertEqual(Note.objects.get(pk=pk).title, "Обновлено")
        self.assertEqual(self.client.delete(f"/api/notes/{pk}/").status_code, 200)
        self.assertIsNotNone(Note.objects.get(pk=pk).deleted_at)

    def test_cannot_modify_other_users_data(self):
        for url in [
            f"/api/files/{self.other_file.pk}/",
            f"/api/notes/{self.other_note.pk}/",
        ]:
            self.assertEqual(
                self.send("patch", url, {"content": "attack"}).status_code, 404
            )
            self.assertEqual(self.client.delete(url).status_code, 404)
        self.other_file.refresh_from_db()
        self.assertEqual(self.other_file.content, "not yours")

    def test_invalid_json(self):
        for content in ["{invalid", "[]", "null"]:
            response = self.client.post(
                "/api/files/", content, content_type="application/json"
            )
            self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.send("post", "/api/files/", {"name": "  "}).status_code, 400
        )

    def test_settings_are_persistent_and_validated(self):
        self.assertEqual(
            self.send(
                "patch",
                "/api/settings/",
                {"wallpaper": "ocean", "display_name": "Друг"},
            ).status_code,
            200,
        )
        pref = Preference.objects.get(owner=self.user)
        self.assertEqual(pref.wallpaper, "ocean")
        self.assertEqual(pref.display_name, "Друг")
        self.send("patch", "/api/settings/", {"wallpaper": "not-a-wallpaper"})
        pref.refresh_from_db()
        self.assertEqual(pref.wallpaper, "ocean")

    def test_non_staff_cannot_access_admin(self):
        self.assertRedirects(self.client.get("/admin/"), "/admin/login/?next=/admin/")

    def test_wrong_methods(self):
        self.assertEqual(self.client.get("/api/files/").status_code, 405)
        self.assertEqual(self.client.post("/api/state/").status_code, 405)
        self.assertEqual(self.client.get("/api/settings/").status_code, 405)


class RegistrationTests(TestCase):
    def setUp(self):
        self.config = SystemConfig.objects.create()

    def payload(self, **overrides):
        data = {
            "username": "newuser",
            "display_name": "Новый друг",
            "email": "friend@example.com",
            "password1": "MyNewOrbit!57921",
            "password2": "MyNewOrbit!57921",
            "is_staff": True,
            "is_superuser": True,
        }
        data.update(overrides)
        return data

    def test_registration_creates_normal_account_and_logs_in(self):
        response = self.client.post("/register/", self.payload())
        self.assertRedirects(response, "/")
        user = get_user_model().objects.get(username="newuser")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password("MyNewOrbit!57921"))
        self.assertEqual(Preference.objects.get(owner=user).display_name, "Новый друг")
        self.assertTrue(self.client.get("/api/state/").json()["authenticated"])
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_invalid_and_duplicate_registration(self):
        for data in [
            self.payload(password2="different"),
            self.payload(password1="123", password2="123"),
            self.payload(email="not an email"),
        ]:
            response = self.client.post("/register/", data)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
        self.assertFalse(get_user_model().objects.exists())
        self.client.post("/register/", self.payload())
        self.client.logout()
        response = self.client.post("/register/", self.payload())
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_registration_closed_and_preinstall(self):
        self.config.registration_open = False
        self.config.save()
        self.assertEqual(self.client.get("/register/").status_code, 403)
        self.assertEqual(
            self.client.post("/register/", self.payload()).status_code, 403
        )
        self.assertFalse(get_user_model().objects.exists())
        self.config.delete()
        self.assertRedirects(self.client.get("/register/"), "/install/")

    def test_login_logout_and_safe_redirect(self):
        self.client.post("/register/", self.payload())
        self.client.post("/logout/")
        self.assertFalse(self.client.get("/api/state/").json()["authenticated"])
        response = self.client.post(
            "/login/", {"username": "newuser", "password": "wrong"}
        )
        self.assertContains(response, "Не удалось войти")
        response = self.client.post(
            "/login/",
            {
                "username": "newuser",
                "password": "MyNewOrbit!57921",
                "next": "https://untrusted.example/",
            },
        )
        self.assertRedirects(response, "/")

    def test_registration_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post("/register/", self.payload()).status_code, 403)


class ControlCenterTests(TestCase):
    def setUp(self):
        from .models import Plugin, Theme, StoreApp

        self.Plugin, self.Theme, self.StoreApp = Plugin, Theme, StoreApp
        self.admin = get_user_model().objects.create_superuser(
            "captain", password="AdminPassword!9375"
        )
        self.config = SystemConfig.objects.create(
            active_theme=Theme.objects.get(slug="aurora")
        )
        self.client.force_login(self.admin)

    def test_dashboard_tiles_and_sections(self):
        self.assertContains(
            self.client.get("/admin/"), "Управляйте своим пространством"
        )
        for section, title in [
            ("settings", "Настройки"),
            ("plugins", "Плагины"),
            ("themes", "Темы"),
            ("news", "Новости"),
            ("store", "Магазин приложений"),
        ]:
            response = self.client.get(f"/admin/{section}/")
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, title)
        self.assertEqual(self.client.get("/admin/auth/user/").status_code, 200)
        self.assertEqual(self.client.get("/admin/desktop/document/").status_code, 200)

    def test_sections_require_staff_and_model_permission(self):
        from django.contrib.auth.models import Permission

        user = get_user_model().objects.create_user(
            "member", password="MemberPassword!9375"
        )
        self.client.force_login(user)
        for section in ["settings", "plugins", "themes", "news", "store"]:
            self.assertEqual(self.client.get(f"/admin/{section}/").status_code, 302)
            self.assertEqual(
                self.client.post(f"/admin/{section}/", {}).status_code, 302
            )
        user.is_staff = True
        user.save()
        for section in ["settings", "plugins", "themes", "news", "store"]:
            self.assertEqual(self.client.get(f"/admin/{section}/").status_code, 403)
        user.user_permissions.add(Permission.objects.get(codename="view_news"))
        self.assertEqual(self.client.get("/admin/news/").status_code, 200)
        self.assertEqual(self.client.get("/admin/news/new/").status_code, 403)
        post = self._post()
        self.assertEqual(
            self.client.post(
                "/admin/news/", {"id": post.pk, "action": "publish"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/admin/news/", {"id": post.pk, "action": "delete"}
            ).status_code,
            403,
        )

    def _post(self, **kwargs):
        from .models import News

        return News.objects.create(
            title="Обновление Orbit", content="Новая версия готова.", **kwargs
        )

    def test_settings_persist_and_registration_can_be_disabled(self):
        theme = self.Theme.objects.get(slug="ocean")
        response = self.client.post(
            "/admin/settings/",
            {
                "name": "Моя ОС",
                "tagline": "Моё пространство",
                "active_theme": theme.pk,
                "storage_limit_mb": 200,
                "upload_limit_mb": 30,
            },
        )
        self.assertRedirects(response, "/admin/settings/")
        self.config.refresh_from_db()
        self.assertEqual(self.config.name, "Моя ОС")
        self.assertEqual(self.config.storage_limit_mb, 200)
        self.assertEqual(self.config.upload_limit_mb, 30)
        self.assertFalse(self.config.registration_open)
        catalog = self.client.get("/api/catalog/").json()
        self.assertEqual(catalog["default_theme"], "ocean")
        self.assertEqual(catalog["system_name"], "Моя ОС")
        self.assertFalse(catalog["registration_open"])

    def test_plugin_toggle_enforced_on_note_api_without_deletion(self):
        plugin = self.Plugin.objects.get(slug="notes")
        note = Note.objects.create(owner=self.admin, title="Сохранённая")
        response = self.client.post(
            "/admin/plugins/", {"id": plugin.pk, "action": "disable"}
        )
        self.assertRedirects(response, "/admin/plugins/")
        self.assertEqual(self.client.get("/api/state/").json()["notes"], [])
        self.assertEqual(
            self.client.post(
                "/api/notes/", "{}", content_type="application/json"
            ).status_code,
            403,
        )
        self.assertEqual(self.client.delete(f"/api/notes/{note.pk}/").status_code, 403)
        self.assertTrue(Note.objects.filter(pk=note.pk).exists())
        self.client.post("/admin/plugins/", {"id": plugin.pk, "action": "enable"})
        self.assertEqual(len(self.client.get("/api/state/").json()["notes"]), 1)

    def test_theme_install_activate_and_in_use_guard(self):
        theme = self.Theme.objects.get(slug="forest")
        self.assertNotIn(
            "forest",
            [t["slug"] for t in self.client.get("/api/catalog/").json()["themes"]],
        )
        self.client.post("/admin/themes/", {"slug": "forest", "action": "install"})
        self.assertIn(
            "forest",
            [t["slug"] for t in self.client.get("/api/catalog/").json()["themes"]],
        )
        self.client.post("/admin/themes/", {"slug": "forest", "action": "activate"})
        self.assertEqual(self.client.get("/api/state/").json()["wallpaper"], "forest")
        self.client.post("/admin/themes/", {"slug": "forest", "action": "uninstall"})
        theme.refresh_from_db()
        self.assertTrue(theme.installed)
        self.client.post("/admin/themes/", {"slug": "ocean", "action": "activate"})
        Preference.objects.filter(owner=self.admin).update(wallpaper="forest")
        self.client.post("/admin/themes/", {"slug": "forest", "action": "uninstall"})
        theme.refresh_from_db()
        self.assertTrue(theme.installed)
        Preference.objects.filter(owner=self.admin).update(wallpaper="")
        self.client.post("/admin/themes/", {"slug": "forest", "action": "uninstall"})
        theme.refresh_from_db()
        self.assertFalse(theme.installed)

    def test_store_install_uninstall_and_search(self):
        self.assertEqual(self.client.get("/api/catalog/").json()["apps"], [])
        self.client.post("/admin/store/", {"slug": "calculator", "action": "install"})
        self.assertEqual(
            [a["slug"] for a in self.client.get("/api/catalog/").json()["apps"]],
            ["calculator"],
        )
        self.assertContains(
            self.client.get("/admin/store/?q=Калькулятор"), "Калькулятор"
        )
        self.assertNotContains(
            self.client.get("/admin/store/?q=Калькулятор"), "app-focus"
        )
        self.client.post("/admin/store/", {"slug": "calculator", "action": "uninstall"})
        self.assertEqual(self.client.get("/api/catalog/").json()["apps"], [])
        self.assertEqual(
            self.client.post(
                "/admin/store/", {"slug": "shell", "action": "install"}
            ).status_code,
            404,
        )

    def test_news_crud_and_publication(self):
        from .models import News

        self.assertEqual(self.client.get("/api/news/").status_code, 403)
        self.client.post("/admin/store/", {"slug": "news", "action": "install"})
        response = self.client.post(
            "/admin/news/new/", {"title": "Первая новость", "content": "Привет, Orbit!"}
        )
        self.assertRedirects(response, "/admin/news/")
        post = News.objects.get()
        self.assertFalse(post.is_published)
        self.assertEqual(self.client.get("/api/news/").json()["posts"], [])
        self.client.post("/admin/news/", {"id": post.pk, "action": "publish"})
        self.client.logout()
        self.assertEqual(
            self.client.get("/api/news/").json()["posts"][0]["title"], "Первая новость"
        )
        self.client.force_login(self.admin)
        self.client.post(
            f"/admin/news/{post.pk}/",
            {
                "title": "Обновлено",
                "content": "<script>example</script>",
                "is_published": "on",
            },
        )
        self.assertContains(self.client.get("/admin/news/"), "&lt;script&gt;")
        self.client.post("/admin/news/", {"id": post.pk, "action": "unpublish"})
        self.assertEqual(self.client.get("/api/news/").json()["posts"], [])
        self.client.post("/admin/news/", {"id": post.pk, "action": "delete"})
        self.assertFalse(News.objects.exists())

    def test_csrf_and_method_guards(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        for section in ["settings", "plugins", "themes", "news", "store"]:
            self.assertEqual(client.post(f"/admin/{section}/", {}).status_code, 403)
            self.assertEqual(self.client.delete(f"/admin/{section}/").status_code, 405)
        self.assertEqual(
            self.client.post(
                "/admin/plugins/", {"id": "invalid", "action": "disable"}
            ).status_code,
            404,
        )

    def test_user_theme_selection_requires_installed_theme(self):
        from django.core.exceptions import ValidationError

        self.client.patch(
            "/api/settings/",
            json.dumps({"wallpaper": "forest"}),
            content_type="application/json",
        )
        self.assertNotEqual(
            Preference.objects.get(owner=self.admin).wallpaper, "forest"
        )
        theme = self.Theme.objects.get(slug="forest")
        theme.color_a = "red;background:url(test)"
        with self.assertRaises(ValidationError):
            theme.full_clean()
