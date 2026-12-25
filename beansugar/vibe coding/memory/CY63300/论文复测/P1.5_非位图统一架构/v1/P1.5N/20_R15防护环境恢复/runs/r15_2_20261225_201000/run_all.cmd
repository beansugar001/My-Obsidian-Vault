@echo off
setlocal
set "PY=D:\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -B "%~dp0build_and_run.py"
if errorlevel 1 exit /b %ERRORLEVEL%
"%PY%" -B "%~dp0verify_r15.py" --root "%~dp0"
exit /b %ERRORLEVEL%
