import io
import base64
import json
import re
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path

from PIL import Image
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from .models import (
    Document,
    Note,
    Preference,
    SystemConfig,
    Theme,
    StoreApp,
    UserApp,
    DocumentVersion,
    ShareLink,
    Folder,
    Bookmark,
    CalendarEntry,
    ChatMessage,
    AuditEvent,
    RecoveryCode,
)


class WorkspaceTests(TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.override = override_settings(
            MEDIA_ROOT=Path(self.directory.name),
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        )
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.user = get_user_model().objects.create_user(
            "astronaut", email="one@example.com", password="MyOrbit!789421"
        )
        self.other = get_user_model().objects.create_user(
            "friend", password="FriendOrbit!789421"
        )
        self.pref = Preference.objects.create(owner=self.user)
        self.config = SystemConfig.objects.create(
            active_theme=Theme.objects.get(slug="aurora")
        )
        self.client.force_login(self.user)

    def send(self, method, url, data=None):
        return getattr(self.client, method)(
            url, json.dumps(data or {}), content_type="application/json"
        )

    def png(self):
        output = io.BytesIO()
        Image.new("RGB", (8, 8), "#b6a0d8").save(output, format="PNG")
        return SimpleUploadedFile(
            "photo.png", output.getvalue(), content_type="image/png"
        )

    def test_binary_upload_private_preview_and_download(self):
        response = self.client.post(
            "/api/upload/", {"file": self.png(), "folder": "Картинки/Личные"}
        )
        self.assertEqual(response.status_code, 201)
        file = Document.objects.get()
        self.assertEqual(file.media_type, "image/png")
        self.assertGreater(file.byte_size, 0)
        self.assertTrue(
            Folder.objects.filter(owner=self.user, path="Картинки/Личные").exists()
        )
        content = self.client.get(f"/api/files/{file.pk}/content/")
        self.assertEqual(content.status_code, 200)
        self.assertEqual(content["X-Content-Type-Options"], "nosniff")
        self.assertTrue(b"".join(content.streaming_content).startswith(b"\x89PNG"))
        download = self.client.get(f"/api/files/{file.pk}/content/?download=1")
        self.assertIn("attachment", download["Content-Disposition"])
        download.close()
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(f"/api/files/{file.pk}/content/").status_code, 404
        )
        self.client.logout()
        self.assertEqual(
            self.client.get(f"/api/files/{file.pk}/content/").status_code, 401
        )

    def test_active_upload_types_are_download_only(self):
        response = self.client.post(
            "/api/upload/",
            {
                "file": SimpleUploadedFile(
                    "page.html", b"<script>alert(1)</script>", content_type="text/html"
                )
            },
        )
        file = Document.objects.get(pk=response.json()["id"])
        self.assertEqual(file.media_type, "application/octet-stream")
        response = self.client.get(f"/api/files/{file.pk}/content/")
        self.assertIn("attachment", response["Content-Disposition"])
        response.close()
        self.assertEqual(
            self.client.post(
                "/api/upload/", {"file": SimpleUploadedFile("bad.png", b"<html>")}
            ).status_code,
            400,
        )

    def test_corrupt_png_returns_validation_error(self):
        content = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jVioAAAAASUVORK5CYII="
        )
        response = self.client.post(
            "/api/upload/", {"file": SimpleUploadedFile("broken.png", content)}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_pdf_can_be_embedded_only_on_same_origin(self):
        response = self.client.post(
            "/api/upload/",
            {"file": SimpleUploadedFile("document.pdf", b"%PDF-1.4\n%%EOF")},
        )
        response = self.client.get(
            "/api/files/" + str(response.json()["id"]) + "/content/"
        )
        self.assertEqual(response["X-Frame-Options"], "SAMEORIGIN")
        response.close()

    def test_upload_and_storage_limits(self):
        self.pref.storage_limit_mb = 1
        self.pref.upload_limit_mb = 1
        self.pref.save()
        response = self.client.post(
            "/api/upload/",
            {"file": SimpleUploadedFile("big.bin", b"x" * (1024**2 + 1))},
        )
        self.assertEqual(response.status_code, 400)
        Document.objects.create(
            owner=self.user, name="space.txt", content="x" * (1024**2 - 20)
        )
        self.assertEqual(
            self.send(
                "post", "/api/files/", {"name": "overflow.txt", "content": "x" * 30}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.send(
                "post", "/api/notes/", {"title": "Too big", "content": "x" * 30}
            ).status_code,
            400,
        )
        self.assertEqual(Document.objects.count(), 1)

    def test_trash_restoration_and_permanent_delete(self):
        file = Document.objects.create(
            owner=self.user, name="restore.txt", content="hello"
        )
        self.client.delete(f"/api/files/{file.pk}/")
        state = self.client.get("/api/state/").json()
        self.assertEqual(state["files"], [])
        self.assertEqual(state["trash"]["files"][0]["id"], file.pk)
        self.assertEqual(
            self.client.get(f"/api/files/{file.pk}/content/").status_code, 404
        )
        self.send("post", f"/api/trash/files/{file.pk}/")
        self.assertEqual(len(self.client.get("/api/state/").json()["files"]), 1)
        self.client.delete(f"/api/files/{file.pk}/")
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.delete(f"/api/trash/files/{file.pk}/").status_code, 404
        )
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.delete(f"/api/trash/files/{file.pk}/").status_code, 200
        )
        self.assertFalse(Document.objects.filter(pk=file.pk).exists())
        note = Note.objects.create(owner=self.user, content="a note")
        self.client.delete(f"/api/notes/{note.pk}/")
        self.send("post", f"/api/trash/notes/{note.pk}/")
        self.assertIsNone(Note.objects.get(pk=note.pk).deleted_at)

    def test_versions_are_private_and_restorable(self):
        file = Document.objects.create(
            owner=self.user, name="version.txt", content="old"
        )
        self.send("patch", f"/api/files/{file.pk}/", {"content": "new"})
        version = DocumentVersion.objects.get(document=file)
        self.assertEqual(version.content, "old")
        self.assertEqual(
            self.client.get(f"/api/files/{file.pk}/versions/").json()["versions"][0][
                "id"
            ],
            version.pk,
        )
        self.send("post", f"/api/files/{file.pk}/versions/", {"id": version.pk})
        self.assertEqual(Document.objects.get(pk=file.pk).content, "old")
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(f"/api/files/{file.pk}/versions/").status_code, 404
        )
        self.client.force_login(self.user)
        self.client.delete(f"/api/files/{file.pk}/versions/")
        self.assertEqual(DocumentVersion.objects.filter(document=file).count(), 0)

    def test_expiring_shares_and_revocation(self):
        file = Document.objects.create(
            owner=self.user, name="share.txt", content="shared content"
        )
        response = self.send("post", f"/api/files/{file.pk}/shares/", {"hours": 1})
        link = response.json()["links"][0]
        visitor = Client()
        result = visitor.get(link["url"])
        self.assertEqual(b"".join(result.streaming_content), b"shared content")
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.delete(f'/api/shares/{link["token"]}/').status_code, 404
        )
        self.client.force_login(self.user)
        self.client.delete(f'/api/shares/{link["token"]}/')
        self.assertEqual(visitor.get(link["url"]).status_code, 404)
        expired = ShareLink.objects.create(
            document=file, expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(visitor.get(f"/s/{expired.token}/").status_code, 404)
        live = ShareLink.objects.create(
            document=file, expires_at=timezone.now() + timedelta(hours=1)
        )
        self.client.delete(f"/api/files/{file.pk}/")
        self.assertFalse(ShareLink.objects.filter(pk=live.pk).exists())
        self.assertEqual(
            self.send(
                "post", f"/api/files/{file.pk}/shares/", {"hours": 900}
            ).status_code,
            404,
        )

    def test_folders_nested_move_and_trash(self):
        self.send("post", "/api/folders/", {"path": "Документы/Проект/Этап"})
        file = Document.objects.create(
            owner=self.user,
            name="inside.txt",
            folder="Документы/Проект/Этап",
            content="yes",
        )
        parent = Folder.objects.get(owner=self.user, path="Документы/Проект")
        response = self.send(
            "patch", f"/api/folders/{parent.pk}/", {"path": "Работа/Новый проект"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Document.objects.get(pk=file.pk).folder, "Работа/Новый проект/Этап"
        )
        self.assertEqual(
            self.send("post", "/api/folders/", {"path": "../bad"}).status_code, 400
        )
        self.assertEqual(
            self.send(
                "patch",
                f"/api/folders/{parent.pk}/",
                {"path": "Работа/Новый проект/Внутри"},
            ).status_code,
            400,
        )
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.delete(f"/api/folders/{parent.pk}/").status_code, 404
        )
        self.client.force_login(self.user)
        self.client.delete(f"/api/folders/{parent.pk}/")
        self.assertIsNotNone(Document.objects.get(pk=file.pk).deleted_at)

    def test_personal_apps_do_not_affect_other_users(self):
        self.assertFalse(StoreApp.objects.get(slug="calendar").installed)
        self.assertEqual(
            self.send(
                "post", "/api/store/calendar/", {"action": "install"}
            ).status_code,
            200,
        )
        self.assertIn(
            "calendar",
            [app["slug"] for app in self.client.get("/api/catalog/").json()["apps"]],
        )
        self.client.force_login(self.other)
        self.assertNotIn(
            "calendar",
            [app["slug"] for app in self.client.get("/api/catalog/").json()["apps"]],
        )
        self.client.force_login(self.user)
        self.send("post", "/api/store/calendar/", {"action": "uninstall"})
        self.assertNotIn(
            "calendar",
            [app["slug"] for app in self.client.get("/api/catalog/").json()["apps"]],
        )

    def test_global_search_keeps_private_boundaries(self):
        Document.objects.create(owner=self.user, name="Own needle")
        Document.objects.create(owner=self.other, name="Secret needle")
        Note.objects.create(owner=self.user, title="Needle note")
        Note.objects.create(owner=self.other, title="Private needle")
        data = self.client.get("/api/search/?q=needle").json()
        self.assertEqual([file["name"] for file in data["files"]], ["Own needle"])
        self.assertEqual([note["title"] for note in data["notes"]], ["Needle note"])

    def test_markdown_sanitizes_html_and_urls(self):
        response = self.send(
            "post",
            "/api/markdown/",
            {
                "content": "# Heading\n\n<script>alert(1)</script>\n\n[bad](javascript:alert(1))\n\n**bold**"
            },
        )
        html = response.json()["html"]
        self.assertIn("<h1>Heading</h1>", html)
        self.assertIn("<strong>bold</strong>", html)
        self.assertNotIn("<script", html)
        self.assertNotIn('href="javascript:', html)

    def test_calendar_tasks_and_reminders(self):
        starts = (timezone.now() + timedelta(hours=1)).isoformat()
        reminder = (timezone.now() - timedelta(minutes=1)).isoformat()
        response = self.send(
            "post",
            "/api/calendar/",
            {
                "title": "Task",
                "starts_at": starts,
                "is_task": True,
                "reminder_at": reminder,
            },
        )
        self.assertEqual(response.status_code, 200)
        pk = response.json()["id"]
        self.assertEqual(
            self.client.get("/api/reminders/").json()["entries"][0]["id"], pk
        )
        self.send("post", "/api/reminders/", {"ids": [pk]})
        self.assertEqual(self.client.get("/api/reminders/").json()["entries"], [])
        self.send("patch", f"/api/calendar/{pk}/", {"completed": True})
        self.assertTrue(CalendarEntry.objects.get(pk=pk).completed)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/api/calendar/").json()["entries"], [])
        self.assertEqual(self.client.delete(f"/api/calendar/{pk}/").status_code, 404)

    def test_bookmarks_validate_protocol_and_owner(self):
        self.assertEqual(
            self.send(
                "post",
                "/api/bookmarks/",
                {"title": "Bad", "url": "javascript:alert(1)"},
            ).status_code,
            400,
        )
        response = self.send(
            "post",
            "/api/bookmarks/",
            {"title": "Good", "url": "https://example.com", "category": "Работа"},
        )
        pk = response.json()["id"]
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/api/bookmarks/").json()["bookmarks"], [])
        self.assertEqual(self.client.delete(f"/api/bookmarks/{pk}/").status_code, 404)

    def test_chat_only_returns_own_conversations(self):
        third = get_user_model().objects.create_user("third")
        self.send(
            "post", "/api/chat/", {"recipient": self.other.pk, "content": "hello"}
        )
        ChatMessage.objects.create(
            sender=self.other, recipient=third, content="not yours"
        )
        data = self.client.get(f"/api/chat/?with={self.other.pk}").json()
        self.assertEqual(
            [message["content"] for message in data["messages"]], ["hello"]
        )
        self.assertEqual(
            self.client.get(f"/api/chat/?with={third.pk}").json()["messages"], []
        )
        self.assertEqual(
            self.send(
                "post", "/api/chat/", {"recipient": self.user.pk, "content": "self"}
            ).status_code,
            400,
        )

    def test_workspace_appearance_and_wallpaper(self):
        response = self.send(
            "patch",
            "/api/settings/",
            {
                "workspace": [{"app": "files", "x": 20, "y": 30, "w": 600, "h": 500}],
                "pinned_apps": ["files", "notes"],
                "theme_mode": "dark",
                "accent": "#aabbcc",
                "icon_positions": {"files": [40, 50]},
            },
        )
        self.assertEqual(response.status_code, 200)
        data = self.client.get("/api/state/").json()
        self.assertEqual(data["theme_mode"], "dark")
        self.assertEqual(data["workspace"][0]["app"], "files")
        self.assertEqual(
            self.send(
                "patch", "/api/settings/", {"accent": "red;background:red"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.send("patch", "/api/settings/", {"workspace": "invalid"}).status_code,
            400,
        )
        response = self.client.post("/api/wallpaper/", {"file": self.png()})
        self.assertEqual(response.status_code, 200, response.content)
        self.pref.refresh_from_db()
        previous = self.pref.custom_wallpaper.name
        self.assertTrue(self.pref.custom_wallpaper.storage.exists(previous))
        response = self.client.post("/api/wallpaper/", {"file": self.png()})
        self.assertEqual(response.status_code, 200, response.content)
        self.pref.refresh_from_db()
        self.assertFalse(self.pref.custom_wallpaper.storage.exists(previous))
        self.assertTrue(
            self.pref.custom_wallpaper.storage.exists(self.pref.custom_wallpaper.name)
        )
        self.client.delete("/api/wallpaper/")
        self.pref.refresh_from_db()
        self.assertFalse(self.pref.custom_wallpaper)

    def test_new_routes_require_authentication_and_csrf(self):
        visitor = Client()
        for path in [
            "/api/search/",
            "/api/calendar/",
            "/api/bookmarks/",
            "/api/chat/",
            "/api/reminders/",
        ]:
            self.assertEqual(visitor.get(path).status_code, 401)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(
            csrf_client.post(
                "/api/calendar/", "{}", content_type="application/json"
            ).status_code,
            403,
        )
        self.assertEqual(
            csrf_client.post("/api/upload/", {"file": self.png()}).status_code, 403
        )


class SecurityTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "secure", email="secure@example.com", password="OrbitSecurity!57921"
        )
        Preference.objects.create(owner=self.user)
        SystemConfig.objects.create()

    def test_two_factor_setup_confirmation_and_recovery(self):
        self.client.force_login(self.user)
        response = self.client.post(
            "/account/security/", {"action": "begin", "password": "wrong"}
        )
        self.assertFalse(TOTPDevice.objects.filter(user=self.user).exists())
        self.client.post(
            "/account/security/", {"action": "begin", "password": "OrbitSecurity!57921"}
        )
        device = TOTPDevice.objects.get(user=self.user, confirmed=False)
        response = self.client.post(
            "/account/security/",
            {"action": "confirm", "token": f"{totp(device.bin_key):06d}"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(RecoveryCode.objects.filter(owner=self.user).count(), 8)
        self.assertTrue(TOTPDevice.objects.get(pk=device.pk).confirmed)
        recovery = response.context["recovery_codes"][0]
        self.client.post("/logout/")
        response = self.client.post(
            "/login/", {"username": "secure", "password": "OrbitSecurity!57921"}
        )
        self.assertRedirects(response, "/auth/otp/")
        self.assertEqual(self.client.get("/api/files/").status_code, 405)
        self.assertFalse(self.client.get("/api/state/").json()["authenticated"])
        response = self.client.post("/auth/otp/", {"token": recovery})
        self.assertRedirects(response, "/")
        self.assertTrue(self.client.get("/api/state/").json()["authenticated"])
        self.assertEqual(RecoveryCode.objects.filter(owner=self.user).count(), 7)
        self.assertNotContains(self.client.get("/account/security/"), recovery)

    def test_password_only_session_and_admin_login_cannot_bypass_otp(self):
        self.user.is_staff = self.user.is_superuser = True
        self.user.save()
        device = TOTPDevice.objects.create(user=self.user, confirmed=True)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/api/state/").status_code, 401)
        response = self.client.post(
            "/admin/login/?next=/admin/",
            {"username": "secure", "password": "OrbitSecurity!57921"},
        )
        self.assertRedirects(response, "/auth/otp/")
        response = self.client.post(
            "/auth/otp/", {"token": f"{totp(device.bin_key):06d}"}
        )
        self.assertRedirects(response, "/admin/")
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_recovery_code_is_one_time(self):
        TOTPDevice.objects.create(user=self.user, confirmed=True)
        RecoveryCode.objects.create(
            owner=self.user, code_hash=make_password("test-recovery")
        )
        self.client.post(
            "/login/", {"username": "secure", "password": "OrbitSecurity!57921"}
        )
        self.client.post("/auth/otp/", {"token": "test-recovery"})
        self.client.post("/logout/")
        self.client.post(
            "/login/", {"username": "secure", "password": "OrbitSecurity!57921"}
        )
        response = self.client.post("/auth/otp/", {"token": "test-recovery"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(self.client.get("/api/state/").json()["authenticated"])

    @override_settings(ORBIT_AUTH_LIMIT=2)
    def test_authentication_rate_limit(self):
        for _ in range(2):
            self.assertEqual(
                self.client.post(
                    "/login/", {"username": "secure", "password": "wrong"}
                ).status_code,
                200,
            )
        response = self.client.post(
            "/admin/login/", {"username": "secure", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "600")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_email_confirmation_and_password_reset(self):
        self.client.force_login(self.user)
        self.client.post("/account/email/send/")
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(
            r"http://testserver(/account/email/verify/[^\s]+)", mail.outbox[0].body
        ).group(1)
        self.assertEqual(self.client.get(link).status_code, 200)
        self.assertTrue(Preference.objects.get(owner=self.user).email_verified)
        self.assertEqual(
            self.client.get(link.rstrip("/") + "changed/").status_code, 400
        )
        self.client.logout()
        self.client.post("/password-reset/", {"email": "secure@example.com"})
        self.assertEqual(len(mail.outbox), 2)
        reset = re.search(
            r"http://testserver(/reset/[^\s]+)", mail.outbox[1].body
        ).group(1)
        response = self.client.get(reset)
        response = self.client.post(
            response.url,
            {
                "new_password1": "BrandNewOrbit!741852",
                "new_password2": "BrandNewOrbit!741852",
            },
        )
        self.assertRedirects(response, "/reset/done/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("BrandNewOrbit!741852"))

    def test_news_editor_role_and_admin_app_creation(self):
        admin = get_user_model().objects.create_superuser(
            "admin", password="AdminOrbit!753159"
        )
        self.client.force_login(admin)
        response = self.client.post(
            "/admin/store/new/",
            {
                "slug": "ext-portal",
                "name": "Портал",
                "description": "Мой сервис",
                "category": "Работа",
                "version": "1.0",
                "kind": "link",
                "launch_url": "https://example.com/app",
                "listed": "on",
            },
        )
        self.assertRedirects(response, "/admin/store/")
        self.assertEqual(
            StoreApp.objects.get(slug="ext-portal").launch_url,
            "https://example.com/app",
        )
        invalid = {
            "slug": "ext-bad",
            "name": "Bad",
            "description": "bad",
            "category": "Bad",
            "version": "1",
            "kind": "link",
            "launch_url": "javascript:alert(1)",
            "listed": "on",
        }
        self.assertEqual(
            self.client.post("/admin/store/new/", invalid).status_code, 200
        )
        self.assertFalse(StoreApp.objects.filter(slug="ext-bad").exists())
        self.user.is_staff = True
        self.user.save()
        self.user.groups.add(Group.objects.get(name="Редактор новостей"))
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/admin/news/new/").status_code, 200)
        self.assertEqual(self.client.get("/admin/store/new/").status_code, 403)
        self.assertEqual(self.client.get("/admin/settings/").status_code, 403)
        self.assertEqual(self.client.get("/admin/auth/user/").status_code, 403)

    def test_user_admin_supports_roles_and_quotas(self):
        admin = get_user_model().objects.create_superuser(
            "admin", password="AdminOrbit!753159"
        )
        self.client.force_login(admin)
        self.assertContains(
            self.client.get(f"/admin/auth/user/{self.user.pk}/change/"), "Роль Orbit"
        )
        self.assertContains(
            self.client.get(f"/admin/auth/user/{self.user.pk}/change/"), "Личная квота"
        )
        response = self.client.post(
            "/admin/auth/user/add/",
            {
                "username": "editor",
                "email": "editor@example.com",
                "password1": "EditorPassword!753159",
                "password2": "EditorPassword!753159",
                "role": "editor",
                "preference-TOTAL_FORMS": "0",
                "preference-INITIAL_FORMS": "0",
                "preference-MIN_NUM_FORMS": "0",
                "preference-MAX_NUM_FORMS": "1",
            },
        )
        self.assertEqual(response.status_code, 302)
        editor = get_user_model().objects.get(username="editor")
        self.assertTrue(editor.is_staff)
        self.assertFalse(editor.is_superuser)
        self.assertTrue(editor.has_perm("desktop.change_news"))
        self.assertFalse(editor.has_perm("desktop.change_storeapp"))


class BackupTests(TransactionTestCase):
    def test_backup_integrity_and_sensitive_admin_permissions(self):
        from .backups import make_backup

        user = get_user_model().objects.create_superuser(
            "backup-admin", password="BackupOrbit!579213"
        )
        Document.objects.create(owner=user, name="backup.txt", content="preserved")
        with tempfile.TemporaryDirectory() as directory, override_settings(
            MEDIA_ROOT=Path(directory)
        ):
            with make_backup() as output, zipfile.ZipFile(output) as archive:
                self.assertIsNone(archive.testzip())
                self.assertIn("database.sqlite3", archive.namelist())
                self.assertEqual(
                    json.loads(archive.read("manifest.json"))["version"], "2.0"
                )
        ordinary = get_user_model().objects.create_user("ordinary")
        self.client.force_login(ordinary)
        self.assertEqual(self.client.get("/admin/backups/").status_code, 302)

    def test_restore_rejects_zip_slip(self):
        from django.core.management.base import CommandError
        from .backups import restore_backup

        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr("../escape", "not allowed")
        output.seek(0)
        with tempfile.TemporaryDirectory() as directory, override_settings(
            MEDIA_ROOT=Path(directory) / "media",
            ORBIT_BACKUP_DIR=Path(directory) / "backups",
        ):
            with self.assertRaises(CommandError):
                restore_backup(output)
            self.assertFalse((Path(directory) / "escape").exists())
