@echo off
cd /d "%~dp0"
python -B run.py smoke
exit /b %errorlevel%
