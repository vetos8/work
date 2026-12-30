import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, RequestFactory, TestCase, override_settings

from .models import (
    AuditEvent,
    Document,
    Preference,
    PythonApplication,
    PythonAppState,
    StoreApp,
    SystemConfig,
    UserApp,
)
from .python_apps import (
    AppContext,
    MAX_SOURCE_BYTES,
    install_application,
    parse_application,
)

EXAMPLE = Path(settings.BASE_DIR) / "examples" / "hello_orbit.py"


class PythonApplicationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(
            "py-admin", password="OrbitPython!791234"
        )
        cls.user = get_user_model().objects.create_user(
            "py-user", password="UserPython!791234"
        )
        cls.peer = get_user_model().objects.create_user(
            "py-peer", password="PeerPython!791234"
        )
        cls.staff = get_user_model().objects.create_user(
            "py-editor", is_staff=True, password="StaffPython!791234"
        )
        cls.staff.user_permissions.add(
            *Permission.objects.filter(
                codename__in=["view_storeapp", "change_storeapp", "add_storeapp"]
            )
        )
        SystemConfig.objects.create()
        Preference.objects.create(owner=cls.user)

    def setUp(self):
        self.client.force_login(self.admin)

    def source(self):
        return EXAMPLE.read_text()

    def upload(self, source=None, **overrides):
        data = {
            "file": SimpleUploadedFile(
                "hello.py", (source or self.source()).encode("utf-8")
            ),
            "password": "OrbitPython!791234",
            "trust_code": "on",
            "installed": "on",
        }
        data.update(overrides)
        return self.client.post("/admin/store/python/upload/", data)

    def install(self, **kwargs):
        source, metadata = parse_application(
            SimpleUploadedFile("hello.py", self.source().encode())
        )
        return install_application(source, metadata, self.admin, **kwargs)

    def context(self, app, user=None):
        request = RequestFactory().get("/apps/python/" + app.slug + "/")
        request.user = user or self.user
        return AppContext(request, app)

    def test_superuser_can_install_real_py_file(self):
        response = self.upload()
        self.assertRedirects(response, "/admin/store/")
        app = StoreApp.objects.get(slug="py-hello-orbit")
        self.assertEqual(app.kind, "python")
        self.assertEqual(app.python_application.source, self.source())
        self.assertTrue(app.python_application.enabled)
        self.assertTrue(
            AuditEvent.objects.filter(action="python_app_uploaded").exists()
        )
        self.assertContains(self.client.get("/admin/store/"), "Скачать исходник .py")
        self.client.force_login(self.user)
        entry = next(
            app
            for app in self.client.get("/api/catalog/").json()["apps"]
            if app["slug"] == "py-hello-orbit"
        )
        self.assertEqual(entry["launch_url"], "/apps/python/py-hello-orbit/")
        response = self.client.get(entry["launch_url"])
        self.assertContains(response, "py-user")
        self.assertEqual(response["X-Frame-Options"], "SAMEORIGIN")
        self.assertIn("no-store", response["Cache-Control"])

    def test_upload_does_not_execute_top_level_code(self):
        source = self.source().replace(
            "from django.shortcuts import redirect",
            'raise RuntimeError("source must not execute during installation")\nfrom django.shortcuts import redirect',
        )
        self.assertRedirects(self.upload(source), "/admin/store/")
        self.assertTrue(PythonApplication.objects.exists())
        self.client.force_login(self.user)
        with self.assertLogs("desktop.python_apps", level="ERROR"):
            response = self.client.get("/apps/python/py-hello-orbit/")
        self.assertEqual(response.status_code, 503)
        self.assertNotContains(response, "source must not execute", status_code=503)

    def test_non_superuser_cannot_upload_export_or_manage_source(self):
        app = self.install()
        self.client.force_login(self.staff)
        for url in [
            "/admin/store/python/upload/",
            "/admin/store/python/example/",
            f"/admin/store/python/{app.pk}/source/",
            f"/admin/store/{app.pk}/",
        ]:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.upload().status_code, 403)
        self.assertEqual(
            self.client.post(
                f"/admin/store/python/{app.pk}/action/",
                {"action": "enable", "password": "StaffPython!791234", "confirm": "on"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/admin/store/", {"slug": app.slug, "action": "uninstall"}
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get("/admin/store/").status_code, 200)
        self.assertTrue(PythonApplication.objects.get(app=app).enabled)

    def test_password_confirmation_and_csrf_are_required(self):
        self.assertEqual(self.upload(password="wrong").status_code, 200)
        self.assertFalse(PythonApplication.objects.exists())
        self.assertEqual(self.upload(trust_code="").status_code, 200)
        self.assertFalse(PythonApplication.objects.exists())
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.admin)
        self.assertEqual(
            strict.post(
                "/admin/store/python/upload/",
                {
                    "file": SimpleUploadedFile("hello.py", self.source().encode()),
                    "trust_code": "on",
                    "password": "OrbitPython!791234",
                },
            ).status_code,
            403,
        )

    def test_invalid_source_and_manifest_never_install(self):
        invalid = [
            "APP = {",
            "APP = dict(api_version=1)\ndef view(request, app): pass",
            self.source().replace('"api_version": 1', '"api_version": 99'),
            self.source().replace('"slug": "py-hello-orbit"', '"slug": "calculator"'),
            self.source().replace('"slug": "py-hello-orbit"', '"slug": "py-../../bad"'),
            self.source().replace("def view(", "def other("),
            self.source().replace('"version": "1.0"', '"version": "' + "x" * 30 + '"'),
            self.source().replace(
                '"category": "Примеры Python"',
                '"category": "Python", "screenshot_url": "https://["',
            ),
        ]
        for source in invalid:
            with self.subTest(source=source[:80]):
                with self.assertRaises(ValidationError):
                    parse_application(SimpleUploadedFile("app.py", source.encode()))
        with self.assertRaises(ValidationError):
            parse_application(SimpleUploadedFile("app.txt", self.source().encode()))
        with self.assertRaises(ValidationError):
            parse_application(SimpleUploadedFile("app.py", b"\xff"))
        with self.assertRaises(ValidationError):
            parse_application(
                SimpleUploadedFile("app.py", b"x" * (MAX_SOURCE_BYTES + 1))
            )
        self.assertFalse(PythonApplication.objects.exists())

    def test_app_view_requires_login_and_personal_installation(self):
        app = self.install(installed=False)
        visitor = Client()
        self.assertRedirects(
            visitor.get("/apps/python/py-hello-orbit/"),
            "/login/?next=/apps/python/py-hello-orbit/",
        )
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 404
        )
        self.client.post(
            "/api/store/py-hello-orbit/",
            json.dumps({"action": "install"}),
            content_type="application/json",
        )
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 200
        )
        self.client.force_login(self.peer)
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 404
        )
        self.assertTrue(UserApp.objects.filter(owner=self.user, app=app).exists())
        self.client.force_login(self.user)
        self.client.post(
            "/api/store/py-hello-orbit/",
            json.dumps({"action": "uninstall"}),
            content_type="application/json",
        )
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 404
        )

    def test_sdk_stores_personal_data_and_protects_forms_with_csrf(self):
        app = self.install()
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        url = "/apps/python/py-hello-orbit/"
        self.assertEqual(strict.post(url, {"action": "increment"}).status_code, 403)
        strict.get(url)
        token = strict.cookies["csrftoken"].value
        response = strict.post(
            url, {"action": "increment", "csrfmiddlewaretoken": token}
        )
        self.assertRedirects(response, url)
        self.assertEqual(
            PythonAppState.objects.get(app=app, owner=self.user).value, {"count": 1}
        )
        self.assertEqual(self.context(app, self.peer).load(), {})
        self.assertEqual(
            strict.get("/api/state/").json()["storage"]["used"],
            PythonAppState.objects.get(app=app, owner=self.user).byte_size,
        )
        self.assertEqual(strict.delete(url, HTTP_X_CSRFTOKEN=token).status_code, 405)

    def test_sdk_json_and_storage_quotas(self):
        app = self.install()
        context = self.context(app)
        context.save({"text": "привет"})
        self.assertEqual(context.load(), {"text": "привет"})
        with self.assertRaises(ValidationError):
            context.save({"large": "x" * 65536})
        with self.assertRaises(ValidationError):
            context.save({"invalid": float("nan")})
        pref = Preference.objects.get(owner=self.user)
        pref.storage_limit_mb = 1
        pref.save()
        Document.objects.create(
            owner=self.user, name="full.txt", content="x" * (1024**2 - 50)
        )
        with self.assertRaises(ValidationError):
            context.save({"text": "x" * 100})
        self.assertEqual(context.load(), {"text": "привет"})

    def test_duplicate_requires_explicit_replace_and_update_preserves_data(self):
        app = self.install()
        self.context(app).save({"count": 7})
        response = self.upload(
            self.source().replace('"version": "1.0"', '"version": "2.0"')
        )
        self.assertEqual(response.status_code, 200)
        app.refresh_from_db()
        self.assertEqual(app.version, "1.0")
        response = self.upload(
            self.source().replace('"version": "1.0"', '"version": "2.0"'),
            replace_existing="on",
        )
        self.assertRedirects(response, "/admin/store/")
        app.refresh_from_db()
        self.assertEqual(app.version, "2.0")
        self.assertEqual(self.context(app).load(), {"count": 7})
        self.assertEqual(PythonApplication.objects.count(), 1)

    def test_disable_enable_and_delete_without_executing_code(self):
        app = self.install()
        self.context(app).save({"count": 3})
        action_url = f"/admin/store/python/{app.pk}/action/"
        self.client.post(
            action_url, {"action": "disable", "password": "wrong", "confirm": "on"}
        )
        self.assertTrue(PythonApplication.objects.get(app=app).enabled)
        self.client.post(
            action_url,
            {"action": "disable", "password": "OrbitPython!791234", "confirm": "on"},
        )
        self.assertFalse(PythonApplication.objects.get(app=app).enabled)
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 404
        )
        self.assertNotIn(
            app.slug,
            [
                entry["slug"]
                for entry in self.client.get("/api/catalog/").json()["store"]
            ],
        )
        self.assertEqual(
            self.client.post(
                "/api/store/py-hello-orbit/", "{}", content_type="application/json"
            ).status_code,
            404,
        )
        self.client.force_login(self.admin)
        self.client.post(
            action_url,
            {"action": "enable", "password": "OrbitPython!791234", "confirm": "on"},
        )
        self.assertTrue(PythonApplication.objects.get(app=app).enabled)
        self.assertEqual(self.context(app).load(), {"count": 3})
        self.client.post(
            action_url,
            {"action": "delete", "password": "OrbitPython!791234", "confirm": "on"},
        )
        self.assertFalse(StoreApp.objects.filter(pk=app.pk).exists())
        self.assertFalse(PythonAppState.objects.filter(app_id=app.pk).exists())
        self.assertTrue(AuditEvent.objects.filter(action="python_app_delete").exists())

    @override_settings(ORBIT_PYTHON_APPS_ENABLED=False)
    def test_server_kill_switch_blocks_launch_and_install(self):
        # The internal service is used to emulate a previously installed app.
        app = self.install()
        self.assertEqual(self.upload(replace_existing="on").status_code, 200)
        self.assertNotIn(
            app.slug,
            [
                entry["slug"]
                for entry in self.client.get("/api/catalog/").json()["store"]
            ],
        )
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 404
        )
        self.client.post(
            f"/admin/store/python/{app.pk}/action/",
            {"action": "disable", "password": "OrbitPython!791234", "confirm": "on"},
        )
        self.client.post(
            f"/admin/store/python/{app.pk}/action/",
            {"action": "enable", "password": "OrbitPython!791234", "confirm": "on"},
        )
        self.assertFalse(PythonApplication.objects.get(app=app).enabled)

    def test_example_and_export_are_downloads_not_executed(self):
        response = self.client.get("/admin/store/python/example/")
        self.assertEqual(response.content, EXAMPLE.read_bytes())
        self.assertIn("attachment", response["Content-Disposition"])
        app = self.install()
        response = self.client.get(f"/admin/store/python/{app.pk}/source/")
        self.assertEqual(response.content.decode(), self.source())
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", response["Cache-Control"])

    def test_unlisted_and_orphan_apps_cannot_launch(self):
        app = self.install()
        app.listed = False
        app.save()
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 404
        )
        app.listed = True
        app.save()
        app.python_application.delete()
        self.assertEqual(
            self.client.get("/apps/python/py-hello-orbit/").status_code, 404
        )
        self.assertNotIn(
            app.slug,
            [
                entry["slug"]
                for entry in self.client.get("/api/catalog/").json()["apps"]
            ],
        )

    def test_guest_catalog_never_offers_server_python_apps(self):
        app = self.install()
        self.client.logout()
        data = self.client.get("/api/catalog/").json()
        self.assertNotIn(app.slug, [entry["slug"] for entry in data["store"]])
        self.assertNotIn(app.slug, [entry["slug"] for entry in data["apps"]])
