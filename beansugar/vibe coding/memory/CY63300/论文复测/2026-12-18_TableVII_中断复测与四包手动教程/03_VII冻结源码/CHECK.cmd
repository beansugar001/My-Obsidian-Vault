@echo off
cd /d "%~dp0"
python -B run.py check
exit /b %errorlevel%
