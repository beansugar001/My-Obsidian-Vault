@echo off
cd /d "%~dp0"
python -B main.py check
exit /b %errorlevel%
