@echo off
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PY=D:\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -B "%ROOT%\pack_return.py"
exit /b %ERRORLEVEL%
