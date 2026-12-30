from django.contrib.auth import views as auth_views
from django.urls import path
from desktop import views, workspace, security, python_apps
from desktop.admin_site import site

urlpatterns = [
    path("apps/python/<slug:slug>/", python_apps.launch, name="python_app_launch"),
    path("auth/otp/", security.otp_challenge, name="otp_challenge"),
    path("account/security/", security.account_security, name="account_security"),
    path("account/email/send/", security.send_verification, name="send_verification"),
    path(
        "account/email/verify/<str:token>/", security.verify_email, name="verify_email"
    ),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="desktop/password_form.html",
            email_template_name="desktop/reset_email.txt",
            subject_template_name="desktop/reset_subject.txt",
        ),
        name="password_reset",
    ),
    path(
        "password-reset/sent/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="desktop/reset_sent.html"
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="desktop/password_form.html"
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="desktop/reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    path("api/upload/", workspace.upload, name="upload"),
    path("api/files/<int:pk>/content/", workspace.file_content, name="file_content"),
    path("api/files/<int:pk>/versions/", workspace.versions, name="versions"),
    path("api/files/<int:pk>/shares/", workspace.shares, name="shares"),
    path("api/shares/<uuid:token>/", workspace.revoke_share, name="revoke_share"),
    path("s/<uuid:token>/", workspace.shared_file, name="shared_file"),
    path("api/trash/<str:kind>/<int:pk>/", workspace.trash, name="trash"),
    path("api/folders/", workspace.folders, name="folders"),
    path("api/folders/<int:pk>/", workspace.folders, name="folder_detail"),
    path("api/wallpaper/", workspace.wallpaper, name="wallpaper"),
    path("api/store/<slug:slug>/", workspace.install_app, name="install_app"),
    path("api/search/", workspace.search, name="search"),
    path("api/markdown/", workspace.markdown_preview, name="markdown_preview"),
    path("api/calendar/", workspace.calendar, name="calendar"),
    path("api/calendar/<int:pk>/", workspace.calendar, name="calendar_detail"),
    path("api/reminders/", workspace.reminders, name="reminders"),
    path("api/bookmarks/", workspace.bookmarks, name="bookmarks"),
    path("api/bookmarks/<int:pk>/", workspace.bookmarks, name="bookmark_detail"),
    path("api/chat/", workspace.chat, name="chat"),
    path("", views.desktop, name="desktop"),
    path("install/", views.install, name="install"),
    path(
        "login/",
        security.OrbitLoginView.as_view(),
        name="login",
    ),
    path("register/", views.register, name="register"),
    path("api/catalog/", workspace.catalog, name="catalog"),
    path("api/news/", workspace.published_news, name="published_news"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", site.urls),
    path("api/state/", workspace.state, name="state"),
    path("api/files/", workspace.files, name="files"),
    path("api/files/<int:pk>/", workspace.file_detail, name="file_detail"),
    path("api/notes/", workspace.notes, name="notes"),
    path("api/notes/<int:pk>/", workspace.notes, name="note_detail"),
    path("api/settings/", workspace.preferences, name="preferences"),
]
