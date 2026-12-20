@echo off
cd /d "%~dp0"
python -B main.py smoke
exit /b %errorlevel%
