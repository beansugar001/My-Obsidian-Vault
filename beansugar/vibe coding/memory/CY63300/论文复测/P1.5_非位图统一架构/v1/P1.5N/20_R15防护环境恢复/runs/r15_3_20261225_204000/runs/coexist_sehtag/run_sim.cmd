@echo off
setlocal
set "TEMP=D:\sim\R15_clean_20261225\runs\coexist_sehtag\tmp"
set "TMP=D:\sim\R15_clean_20261225\runs\coexist_sehtag\tmp"
set "TMPDIR=D:\sim\R15_clean_20261225\runs\coexist_sehtag\tmp"
set "XILINX_LOCAL_USER_DATA=D:\sim\R15_clean_20261225\runs\coexist_sehtag\tmp\xud"
call "D:\Xilinx\Vivado\2022.2\settings64.bat" > "D:\sim\R15_clean_20261225\runs\coexist_sehtag\step0_settings64.log" 2>&1
if errorlevel 1 exit /b 10
pushd "D:\sim\R15_clean_20261225\runs\coexist_sehtag"
call "D:\Xilinx\Vivado\2022.2\bin\xsim.bat" -f go.f > "D:\sim\R15_clean_20261225\runs\coexist_sehtag\step3_xsim.log" 2>&1
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
