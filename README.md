# Veto Browser — C++ / Qt

Настольный браузер для ПК на **C++17**, **Qt 6 Widgets** и **Qt WebEngine** (Chromium).

## Возможности

- вкладки, включая открытие всплывающих окон сайтов в новой вкладке;
- адресная строка: домены открываются через HTTPS, обычный текст отправляется в поиск Google;
- назад, вперёд, перезагрузка и стартовая страница;
- загрузка файлов с выбором папки и имени;
- закладки в настройках текущего пользователя;
- масштаб от 50% до 250%;
- русскоязычный интерфейс и горячие клавиши: `Ctrl+L`, `Ctrl+T`, `Ctrl+W`, `Ctrl+R`, `Ctrl++`, `Ctrl+-`, `Ctrl+0`.

Qt WebEngine использует Chromium, поэтому большинство современных сайтов отображается так же, как в Chromium-браузерах. Расширения Chrome в этом приложении не поддерживаются.

## Требования для разработки

- CMake 3.21+;
- компилятор с поддержкой C++17 — MSVC 2022 на Windows, Clang или GCC на Linux;
- Qt 6.5+ с компонентом **Qt WebEngine**;
- Ninja (рекомендуется).

### Сборка и запуск на Windows

В примере ниже Qt 6.6.3 с модулем WebEngine установлен в `C:\Qt\6.6.3\msvc2019_64`:

```powershell
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DQt6_DIR="C:\Qt\6.6.3\msvc2019_64\lib\cmake\Qt6"
cmake --build build
.\build\VetoBrowser.exe
```

## Создание переносимой Windows-сборки

Qt-приложение нельзя распространять одним `.exe`: для WebEngine нужны DLL, процесс Chromium и ресурсы. Скрипт собирает папку со всеми нужными файлами и ZIP-архив для распространения.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\build-windows.ps1 -QtPrefix "C:\Qt\6.6.3\msvc2019_64"
```

Результат: `releases\VetoBrowser-Windows.zip`. Пользователь распаковывает архив и запускает `VetoBrowser.exe`; отдельная установка Qt не требуется.

## Автоматическая Windows-сборка

Workflow **Build Windows browser** (`.github/workflows/windows-browser.yml`) устанавливает Qt WebEngine, собирает проект и прикладывает `VetoBrowser-Windows.zip` как GitHub Actions artifact.

## Структура

- `main.cpp` — точка входа;
- `mainwindow.*` — интерфейс браузера и логика вкладок;
- `resources/` — стартовая страница и стили Qt;
- `scripts/build-windows.ps1` — локальная сборка и деплой Qt-зависимостей.

## Нативная Android-версия: Kotlin + Jetpack Compose

Папка `android/` — самостоятельный Android-проект, который переносит основные возможности браузера в нативное приложение на **Kotlin + Jetpack Compose**. Для отображения сайтов используется системный Android `WebView` (Chromium), а не Qt WebEngine: так приложение корректно работает на Android.

### Возможности Android-версии

- вкладки, навигация и стартовая страница;
- ввод адреса или поискового запроса;
- закладки, сохранённые на устройстве;
- загрузка файлов через системный Download Manager;
- масштабирование жестами внутри WebView;
- тёмная Compose-тема, адаптированная для телефона.

### Сборка APK

Требуются Android Studio Ladybug или новее, Android SDK 35 и JDK 17. Откройте папку `android/` в Android Studio либо запустите:

```bash
cd android
./gradlew :app:assembleDebug
```

Готовый APK будет в `android/app/build/outputs/apk/debug/app-debug.apk`.

Workflow **Build Android APK** собирает этот APK автоматически и публикует его как Actions artifact.
