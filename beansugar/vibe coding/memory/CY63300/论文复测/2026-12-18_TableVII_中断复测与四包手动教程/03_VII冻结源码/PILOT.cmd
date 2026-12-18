@echo off
cd /d "%~dp0"
python -B run.py pilot
exit /b %errorlevel%
