@echo off
setlocal
set "WORKDIR=%~dp0"
if "%WORKDIR:~-1%"=="\" set "WORKDIR=%WORKDIR:~0,-1%"
if not exist "%WORKDIR%\tmp" mkdir "%WORKDIR%\tmp"
set "TEMP=%WORKDIR%\tmp"
set "TMP=%WORKDIR%\tmp"
set "TMPDIR=%WORKDIR%\tmp"
set "XILINX_LOCAL_USER_DATA=%WORKDIR%\tmp\xilinx_user_data"
if not exist "%XILINX_LOCAL_USER_DATA%" mkdir "%XILINX_LOCAL_USER_DATA%"

set "VIVADO_ROOT=D:\Xilinx\Vivado\2022.2"
if not exist "%VIVADO_ROOT%\settings64.bat" (
    echo [ERROR] Missing %VIVADO_ROOT%\settings64.bat
    exit /b 10
)
call "%VIVADO_ROOT%\settings64.bat" > "%WORKDIR%\settings64.log" 2>&1
set "RC_SET=%ERRORLEVEL%"
echo RC_SETTINGS64=%RC_SET% > "%WORKDIR%\exit_codes.txt"
if not "%RC_SET%"=="0" exit /b %RC_SET%

pushd "%WORKDIR%"
where xvlog.bat > "%WORKDIR%\tool_paths.txt" 2>&1
where xelab.bat >> "%WORKDIR%\tool_paths.txt" 2>&1
where xsim.bat >> "%WORKDIR%\tool_paths.txt" 2>&1
call "%VIVADO_ROOT%\bin\xsim.bat" -version > "%WORKDIR%\xsim_version.txt" 2>&1

echo [STEP 1] xvlog.bat tb_clock_probe.v
call "%VIVADO_ROOT%\bin\xvlog.bat" tb_clock_probe.v > "%WORKDIR%\step1_xvlog.log" 2>&1
set "RC_XVLOG=%ERRORLEVEL%"
echo RC_XVLOG=%RC_XVLOG% >> "%WORKDIR%\exit_codes.txt"
if not "%RC_XVLOG%"=="0" (
    popd
    exit /b %RC_XVLOG%
)

echo [STEP 2] xelab.bat tb_clock_probe -s CLOCKPROBE
call "%VIVADO_ROOT%\bin\xelab.bat" tb_clock_probe -s CLOCKPROBE > "%WORKDIR%\step2_xelab.log" 2>&1
set "RC_XELAB=%ERRORLEVEL%"
echo RC_XELAB=%RC_XELAB% >> "%WORKDIR%\exit_codes.txt"
if not "%RC_XELAB%"=="0" (
    popd
    exit /b %RC_XELAB%
)

echo [STEP 3] xsim.bat CLOCKPROBE -runall
call "%VIVADO_ROOT%\bin\xsim.bat" CLOCKPROBE -runall > "%WORKDIR%\step3_xsim.log" 2>&1
set "RC_XSIM=%ERRORLEVEL%"
echo RC_XSIM=%RC_XSIM% >> "%WORKDIR%\exit_codes.txt"
popd
exit /b %RC_XSIM%