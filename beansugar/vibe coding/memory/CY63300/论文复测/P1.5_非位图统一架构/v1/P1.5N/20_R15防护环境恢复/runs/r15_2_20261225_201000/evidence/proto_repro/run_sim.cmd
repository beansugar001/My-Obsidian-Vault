@echo off
setlocal
set "TEMP=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp"
set "TMP=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp"
set "TMPDIR=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp"
set "XILINX_LOCAL_USER_DATA=D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\tmp\xud"
call "D:\Xilinx\Vivado\2022.2\settings64.bat" > "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\settings64.log" 2>&1
pushd "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro"
call "D:\Xilinx\Vivado\2022.2\bin\xsim.bat" -f go.f > "D:\sim\R15\r15_2_20261225_201000\runs\proto_repro\xsim_run.log" 2>&1
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%