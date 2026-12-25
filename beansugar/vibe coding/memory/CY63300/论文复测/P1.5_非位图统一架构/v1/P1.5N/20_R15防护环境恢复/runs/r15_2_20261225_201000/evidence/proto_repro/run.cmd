@echo off
setlocal
set "TEMP=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp"
set "TMP=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp"
set "TMPDIR=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp"
set "XILINX_LOCAL_USER_DATA=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp\xud"
if not exist "%XILINX_LOCAL_USER_DATA%" mkdir "%XILINX_LOCAL_USER_DATA%"
call "D:\Xilinx\Vivado\2022.2\settings64.bat" > "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\step0_settings64.log" 2>&1
pushd "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro"
call "D:\Xilinx\Vivado\2022.2\bin\xvlog.bat" -f x.f > "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\step1_xvlog.log" 2>&1
if errorlevel 1 exit /b 11
call "D:\Xilinx\Vivado\2022.2\bin\xelab.bat" d3 -relax -s PROTO > "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\step2_xelab.log" 2>&1
if errorlevel 1 exit /b 12
call "D:\Xilinx\Vivado\2022.2\bin\xsim.bat" -f go.f > "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\step3_xsim.log" 2>&1
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%