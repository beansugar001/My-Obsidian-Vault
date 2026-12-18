@echo off
cd /d "%~dp0"
if not exist RETURN mkdir RETURN
python -V > RETURN\bootstrap.txt 2>&1
if errorlevel 1 goto fail
python -X utf8 -B docs\delivery.py start %*
if errorlevel 1 goto fail
echo Send the indicated ZIP in RETURN
if not defined CY_BATCH pause
exit /b 0
:fail
echo FAILED - send latest FAILED ZIP or bootstrap.txt and screenshot
if not defined CY_BATCH pause
exit /b 1
