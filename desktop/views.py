import json
from functools import wraps
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import Document, Note, Preference, SystemConfig


@ensure_csrf_cookie
def desktop(request):
    return render(request, 'desktop/index.html', {'installed': SystemConfig.objects.exists()})


@require_http_methods(['GET', 'POST'])
def install(request):
    if SystemConfig.objects.exists():
        messages.info(request, 'Система уже установлена. Войдите в свою учётную запись.')
        return redirect('login')
    errors = []
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        email = request.POST.get('email', '').strip()
        system_name = request.POST.get('system_name', 'Orbit OS').strip()[:80] or 'Orbit OS'
        User = get_user_model()
        user = User(username=username, email=email)
        try:
            user.full_clean(exclude=['password', 'last_login', 'date_joined'])
            validate_password(password, user)
            if not username:
                raise ValidationError('Укажите имя пользователя.')
            if password != request.POST.get('confirm_password'):
                raise ValidationError('Пароли не совпадают.')
            with transaction.atomic():
                # A single fixed primary key also prevents simultaneous installations.
                SystemConfig.objects.create(pk=1, name=system_name)
                user = User.objects.create_superuser(username=username, email=email, password=password)
                Preference.objects.create(owner=user, display_name=request.POST.get('display_name', '').strip()[:80])
                Document.objects.create(owner=user, name='Добро пожаловать.txt', content='Это ваше личное пространство Orbit OS. Создавайте файлы, сохраняйте заметки и настраивайте рабочий стол.')
                Note.objects.create(owner=user, title='Мои первые идеи', content='Большие идеи начинаются с маленькой заметки.\n\nЧто вы хотите создать сегодня?')
            login(request, user)
            return redirect('desktop')
        except ValidationError as exc:
            errors = exc.messages
        except IntegrityError:
            if SystemConfig.objects.exists():
                return redirect('login')
            errors = ['Не удалось создать учётную запись. Проверьте логин и попробуйте снова.']
    return render(request, 'desktop/install.html', {'errors': errors})


def api(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'error': 'Войдите в систему, чтобы сохранить изменения.'}, status=401)
        try:
            request.payload = json.loads(request.body or '{}')
            if not isinstance(request.payload, dict):
                raise ValueError()
            return view(request, *args, **kwargs)
        except (json.JSONDecodeError, ValueError, TypeError):
            return JsonResponse({'error': 'Некорректные данные запроса.'}, status=400)
    return wrapped


@require_http_methods(['GET'])
def state(request):
    data = {'authenticated': request.user.is_authenticated, 'installed': SystemConfig.objects.exists()}
    if request.user.is_authenticated:
        pref, _ = Preference.objects.get_or_create(owner=request.user)
        data.update(username=request.user.username, display_name=pref.display_name or request.user.username,
                    wallpaper=pref.wallpaper, is_staff=request.user.is_staff,
                    files=list(Document.objects.filter(owner=request.user).values()),
                    notes=list(Note.objects.filter(owner=request.user).values()))
    return JsonResponse(data)


@require_http_methods(['POST'])
@api
def files(request):
    name = str(request.payload.get('name', '')).strip()[:150]
    if not name:
        return JsonResponse({'error': 'Укажите название файла.'}, status=400)
    obj = Document.objects.create(owner=request.user, name=name,
        content=str(request.payload.get('content', ''))[:1_000_000],
        folder=str(request.payload.get('folder', 'Документы'))[:80])
    return JsonResponse({'id': obj.pk}, status=201)


@require_http_methods(['PATCH', 'DELETE'])
@api
def file_detail(request, pk):
    obj = get_object_or_404(Document, pk=pk, owner=request.user)
    if request.method == 'DELETE':
        obj.delete()
    else:
        obj.content = str(request.payload.get('content', obj.content))[:1_000_000]
        obj.name = str(request.payload.get('name', obj.name)).strip()[:150] or obj.name
        obj.save()
    return JsonResponse({'ok': True})


@require_http_methods(['POST'])
@api
def notes(request):
    obj = Note.objects.create(owner=request.user,
        title=str(request.payload.get('title', 'Новая заметка')).strip()[:150] or 'Новая заметка',
        content=str(request.payload.get('content', ''))[:1_000_000])
    return JsonResponse({'id': obj.pk}, status=201)


@require_http_methods(['PATCH', 'DELETE'])
@api
def note_detail(request, pk):
    obj = get_object_or_404(Note, pk=pk, owner=request.user)
    if request.method == 'DELETE':
        obj.delete()
    else:
        obj.title = str(request.payload.get('title', obj.title)).strip()[:150] or 'Без названия'
        obj.content = str(request.payload.get('content', obj.content))[:1_000_000]
        obj.save()
    return JsonResponse({'ok': True})


@require_http_methods(['PATCH'])
@api
def preferences(request):
    pref, _ = Preference.objects.get_or_create(owner=request.user)
    if request.payload.get('wallpaper') in ['aurora', 'ocean', 'sunset']:
        pref.wallpaper = request.payload['wallpaper']
    if 'display_name' in request.payload:
        pref.display_name = str(request.payload['display_name'])[:80]
    pref.save()
    return JsonResponse({'ok': True})
