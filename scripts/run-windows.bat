@echo off
setlocal
set "ROOT=%~dp0.."
pushd "%ROOT%"
call gradlew.bat run
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
