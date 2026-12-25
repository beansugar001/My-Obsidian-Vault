@echo off
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PY=D:\python\python.exe"
if not exist "%PY%" set "PY=python"
if exist "%ROOT%\SHA256SUMS.txt" (
    echo [verify_only] Checking SHA256SUMS.txt...
    "%PY%" -B -c "import hashlib,pathlib,sys; r=pathlib.Path(sys.argv[1]); bad=[rel for h,rel in (l.split('  ',1) for l in (r/'SHA256SUMS.txt').read_text('utf-8').splitlines() if l.strip()) if not (r/rel).exists() or hashlib.sha256((r/rel).read_bytes()).hexdigest()!=h]; print('SHA256_BAD=',len(bad),bad[:5]); sys.exit(1 if bad else 0)" "%ROOT%"
    if errorlevel 1 exit /b %ERRORLEVEL%
)
echo [verify_only] Running 3-way independent reference verifier + 12 counterexamples...
"%PY%" -B "%ROOT%\verify_r15.py" --root "%ROOT%"
exit /b %ERRORLEVEL%
