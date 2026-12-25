@echo off
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PY=D:\python\python.exe"
if not exist "%PY%" set "PY=python"
echo [run_all] Clean build + 6 Vivado XSim runs + 3-way independent verification in %ROOT%
"%PY%" -B "%ROOT%\build_and_run.py"
if errorlevel 1 exit /b %ERRORLEVEL%
"%PY%" -B "%ROOT%\verify_r15.py" --root "%ROOT%"
exit /b %ERRORLEVEL%
