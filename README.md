# VetoBook — Android-книга на Kotlin + Compose

**VetoBook** — нативное Android-приложение для чтения книги с перелистыванием страниц пальцем. Интерфейс написан на **Kotlin** и **Jetpack Compose**, без WebView и без кроссплатформенной оболочки.

## Возможности

- перелистывание страниц горизонтальным свайпом пальцем;
- небольшая 3D-анимация разворота во время жеста;
- встроенная оригинальная книга «Маяк на краю лета»;
- оглавление для быстрого перехода к главе;
- аппаратная кнопка «Назад» возвращает на предыдущую страницу;
- закладки: добавление и сохранение страниц на устройстве;
- изменение размера шрифта — от 15 до 28 sp;
- светлая, сепия и ночная темы;
- сохранение последней открытой страницы, темы, размера текста и закладок через `SharedPreferences`.

Минимальная версия Android — **8.0 (API 26)**.

## Как открыть проект

Откройте каталог [`android/`](android/) как самостоятельный проект в Android Studio Ladybug или новее. Нужны Android SDK 35 и JDK 17.

### Локальная сборка debug APK

Linux/macOS:

```bash
cd android
./gradlew :app:assembleDebug
```

Windows PowerShell:

```powershell
cd android
.\gradlew.bat :app:assembleDebug
```

APK появится здесь:

```text
android/app/build/outputs/apk/debug/app-debug.apk
```

Debug APK подписан отладочным ключом. Перед публикацией в Google Play создайте release-ключ и настройте подписывание release-сборки.

## Структура

- `android/app/src/main/java/ru/vetobook/reader/MainActivity.kt` — экран ридера, жесты, страницы книги, темы и локальное сохранение;
- `android/app/build.gradle.kts` — Android/Compose зависимости;
- `.github/workflows/android-apk.yml` — автоматическая сборка APK в GitHub Actions.

## CI-сборка APK

Workflow **Build Android APK** запускается при изменениях Android-проекта и вручную. Он публикует `VetoBook-Android-debug` как artifact. Скачайте ZIP, распакуйте его и установите `app-debug.apk` на Android-устройство.
