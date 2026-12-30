@echo off
setlocal
cd /d "%~dp0"
call "%~dp0install.bat" --no-pause
if errorlevel 1 goto failure

echo.
echo   Orbit OS
echo   Desktop:    http://localhost:8000/
echo   Setup:      http://localhost:8000/install/
echo   Admin:      http://localhost:8000/admin/
echo.
echo Keep this window open. Press Ctrl+C to stop the server.
echo This server is for local development, not production hosting.
echo.
".venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000
if errorlevel 1 goto failure
exit /b 0

:failure
echo.
echo Orbit OS could not start. See the error above.
pause
exit /b 1
