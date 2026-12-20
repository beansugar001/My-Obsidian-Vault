@echo off
cd /d "%~dp0"
python -B main.py run
exit /b %errorlevel%
