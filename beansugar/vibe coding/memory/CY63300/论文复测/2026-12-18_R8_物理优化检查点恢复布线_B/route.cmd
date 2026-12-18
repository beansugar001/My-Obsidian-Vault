@echo off
cd /d "%~dp0"
echo %date% %time% > start.txt
call D:\Xilinx\Vivado\2022.2\bin\vivado.bat -mode batch -source route.tcl > console.log 2>&1
echo %errorlevel% > exit.txt
echo %date% %time% > end.txt
