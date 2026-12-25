@echo off
setlocal
set "TEMP=D:\sim\R15_clean_20261225\runs\snap_sehtag\tmp"
set "TMP=D:\sim\R15_clean_20261225\runs\snap_sehtag\tmp"
set "TMPDIR=D:\sim\R15_clean_20261225\runs\snap_sehtag\tmp"
set "XILINX_LOCAL_USER_DATA=D:\sim\R15_clean_20261225\runs\snap_sehtag\tmp\xud"
call "D:\Xilinx\Vivado\2022.2\settings64.bat" > "D:\sim\R15_clean_20261225\runs\snap_sehtag\step0_settings64.log" 2>&1
if errorlevel 1 exit /b 10
pushd "D:\sim\R15_clean_20261225\runs\snap_sehtag"
call "D:\Xilinx\Vivado\2022.2\bin\xvlog.bat" -f x.f > "D:\sim\R15_clean_20261225\runs\snap_sehtag\step1_xvlog.log" 2>&1
if errorlevel 1 (popd & exit /b 11)
call "D:\Xilinx\Vivado\2022.2\bin\xelab.bat" tb_r15_verify -relax -debug typical -s SNAP_SEHTAG > "D:\sim\R15_clean_20261225\runs\snap_sehtag\step2_xelab.log" 2>&1
if errorlevel 1 (popd & exit /b 12)
popd
exit /b 0
