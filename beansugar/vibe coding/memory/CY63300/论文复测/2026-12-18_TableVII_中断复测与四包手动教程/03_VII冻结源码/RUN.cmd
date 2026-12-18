@echo off
cd /d "%~dp0"
python -B run.py run
exit /b %errorlevel%
