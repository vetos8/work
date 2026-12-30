from django.contrib.auth import views as auth_views
from django.urls import path
from desktop import views
from desktop.admin_site import site

urlpatterns = [
    path("", views.desktop, name="desktop"),
    path("install/", views.install, name="install"),
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="desktop/login.html"),
        name="login",
    ),
    path("register/", views.register, name="register"),
    path("api/catalog/", views.catalog, name="catalog"),
    path("api/news/", views.published_news, name="published_news"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", site.urls),
    path("api/state/", views.state, name="state"),
    path("api/files/", views.files, name="files"),
    path("api/files/<int:pk>/", views.file_detail, name="file_detail"),
    path("api/notes/", views.notes, name="notes"),
    path("api/notes/<int:pk>/", views.note_detail, name="note_detail"),
    path("api/settings/", views.preferences, name="preferences"),
]
