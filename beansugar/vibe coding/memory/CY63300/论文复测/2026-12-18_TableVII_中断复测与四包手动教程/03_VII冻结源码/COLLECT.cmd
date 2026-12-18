@echo off
cd /d "%~dp0"
python -B run.py collect
exit /b %errorlevel%
