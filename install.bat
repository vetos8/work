@echo off
setlocal
cd /d "%~dp0"
echo.
echo   Orbit OS - Windows setup
echo.

if exist ".venv\Scripts\python.exe" goto dependencies
if exist ".venv" goto incompatible_environment

py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 goto create_with_launcher
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 goto create_with_python

echo Python 3.10 or newer was not found.
echo Install Python for Windows and enable "Add python.exe to PATH".
echo Then run this file again.
goto failure

:create_with_launcher
py -3 -m venv .venv
if errorlevel 1 goto failure
goto dependencies

:create_with_python
python -m venv .venv
if errorlevel 1 goto failure
goto dependencies

:dependencies
".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 goto incompatible_environment
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failure
".venv\Scripts\python.exe" manage.py migrate --noinput
if errorlevel 1 goto failure
".venv\Scripts\python.exe" manage.py check
if errorlevel 1 goto failure

echo.
echo Setup complete. Run start.bat to start Orbit OS.
echo First-time setup: http://localhost:8000/install/
echo Complete the setup before allowing other people to access the server.
if /i "%~1"=="--no-pause" exit /b 0
pause
exit /b 0

:incompatible_environment
echo.
echo The .venv directory is not a working Windows Python 3.10+ environment.
echo Rename .venv and run setup again. Do not move virtual environments between computers.
echo Your documents are stored in db.sqlite3, not in .venv.
goto failure

:failure
echo.
echo Setup failed. See the error above.
if /i "%~1"=="--no-pause" exit /b 1
pause
exit /b 1
