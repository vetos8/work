from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path
from desktop import views

admin.site.site_header = 'Orbit OS · Управление'
admin.site.site_title = 'Orbit OS Admin'
admin.site.index_title = 'Панель администратора'
urlpatterns = [
    path('', views.desktop, name='desktop'),
    path('install/', views.install, name='install'),
    path('login/', auth_views.LoginView.as_view(template_name='desktop/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('admin/', admin.site.urls),
    path('api/state/', views.state, name='state'),
    path('api/files/', views.files, name='files'),
    path('api/files/<int:pk>/', views.file_detail, name='file_detail'),
    path('api/notes/', views.notes, name='notes'),
    path('api/notes/<int:pk>/', views.note_detail, name='note_detail'),
    path('api/settings/', views.preferences, name='preferences'),
]
