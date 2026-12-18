@echo off
cd /d "%~dp0"
if not exist RETURN mkdir RETURN
set "backend=%~1"
if not defined backend set "backend=xsim"
if exist "D:\Xilinx\Vivado\2022.2\bin\xsim.bat" set "PATH=D:\Xilinx\Vivado\2022.2\bin;%PATH%"
python -V > RETURN\bootstrap.txt 2>&1
if errorlevel 1 goto failed
python -X utf8 -B engine\dispatch.py recover %backend%
if errorlevel 1 goto failed
if not defined CY_BATCH pause
exit /b 0
:failed
echo Send FAILED zip or bootstrap.txt plus console screenshot.
if not defined CY_BATCH pause
exit /b 1
