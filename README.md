# Veto Browser

Настольный браузер для ПК, написанный на **Kotlin**. Интерфейс построен на JavaFX, страницы открываются встроенным движком JavaFX WebView.

## Что реализовано

- вкладки, кнопки назад/вперёд, обновление и переход на главную;
- единая адресная строка: домен открывается по HTTPS, обычный текст ищется в Google;
- всплывающие окна сайтов открываются в новой вкладке;
- локальные закладки, сохранённые в настройках текущего пользователя Windows;
- масштабирование страницы от 50% до 250%;
- горячие клавиши: `Ctrl+L`, `Ctrl+T`, `Ctrl+W`, `Ctrl+R`, `Ctrl++`, `Ctrl+-`, `Ctrl+0`, `Alt+←`, `Alt+→`;
- тёмная стартовая страница и русскоязычный интерфейс.

> WebView использует WebKit, поставляемый с JavaFX. Это полноценное отображение большинства сайтов, но не Chromium: сайты, требующие исключительно новые Chromium API или расширения Chrome, могут работать иначе.

## Быстрый запуск на Windows

### Требования

- **JDK 21** (не JRE), например Eclipse Temurin 21;
- интернет при первом запуске Gradle, чтобы получить зависимости.

Запустите двойным щелчком `scripts\run-windows.bat` или в PowerShell/cmd из корня проекта:

```bat
gradlew.bat run
```

Gradle Wrapper уже добавлен в репозиторий; отдельно ставить Gradle не нужно.

## Сборка `.exe` для Windows

Для установщика нужен **WiX Toolset 3.11** — это требование `jpackage` из JDK. В PowerShell от имени администратора его можно установить так:

```powershell
choco install wixtoolset --version=3.11.2 -y
```

Убедитесь, что `candle.exe` доступен из `PATH`, затем в обычном PowerShell выполните:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\build-windows.ps1
```

Скрипт запускает тесты, автоматически получает официальные JavaFX JMODs для Windows, вызывает `jpackage` и помещает готовый установщик в `releases\`. JMODs добавляют в установленное приложение нативные библиотеки WebView и графики. Получившийся `.exe` содержит собственную Java runtime, поэтому на компьютере конечного пользователя JDK не нужен.

Альтернатива без скрипта:

```bat
gradlew.bat clean test createWindowsExe
```

Установщик появится в `build\jpackage\windows\`.

### Сборка без Windows

`jpackage` создаёт нативные установщики только на целевой ОС: `.exe` нельзя корректно создать на Linux или macOS. Для этого в репозитории есть workflow **Build Windows installer** (`.github/workflows/windows-installer.yml`): запустите его вручную во вкладке Actions GitHub или дождитесь запуска при push. Артефакт `Veto-Browser-Windows` будет содержать `.exe`.

Для проверки упаковки в образ приложения на текущей ОС используйте:

```bash
./gradlew createAppImage
```

## Разработка и проверка

```bash
./gradlew test
./gradlew run
```

Проект использует Kotlin 2.1, Java 21 и JavaFX 21.0.5. Основной код расположен в `src/main/kotlin/ru/vetobrowser/`.
