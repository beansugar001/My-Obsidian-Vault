@echo off
cd /d "%~dp0"
python -B main.py collect
exit /b %errorlevel%
