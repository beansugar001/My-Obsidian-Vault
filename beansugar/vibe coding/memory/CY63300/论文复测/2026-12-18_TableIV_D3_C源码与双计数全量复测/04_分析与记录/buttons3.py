from pathlib import Path as P
import shutil
a=P('TIV_D3');docs=a/'docs';docs.mkdir(exist_ok=True)
for d,mode in [('01_START','start'),('02_RESUME','resume'),('03_RECOVER','recover')]:
 (a/(d+'.cmd')).write_text(r'''@echo off
cd /d "%~dp0"
if not exist RETURN mkdir RETURN
set "backend=%~1"
if not defined backend set "backend=xsim"
if exist "D:\Xilinx\Vivado\2022.2\bin\xsim.bat" set "PATH=D:\Xilinx\Vivado\2022.2\bin;%PATH%"
python -V > RETURN\bootstrap.txt 2>&1
if errorlevel 1 goto failed
python -X utf8 -B engine\dispatch.py '''+mode+r''' %backend%
if errorlevel 1 goto failed
if not defined CY_BATCH pause
exit /b 0
:failed
echo Send FAILED zip or bootstrap.txt plus console screenshot.
if not defined CY_BATCH pause
exit /b 1
''')
(docs/'full.tcl').write_text(r'''set root [file dirname [file dirname [file normalize [info script]]]]
cd $root
puts "D3 XSim formal 260 runs. Type AUTO for automatic or STEP for 13 prompts"
gets stdin answer
if {$answer eq "STEP"} {set job manual} elseif {$answer eq "AUTO"} {set job start} else {error "No selection"}
exec python -X utf8 -B engine/dispatch.py $job xsim <@stdin >@stdout 2>@stderr
''')
for m in ['BASE','SEHTAG','W8']:
 folder='base' if m=='BASE' else 'rtl'
 e=a/'engine'
 cfg=(e/'config.txt').read_text().split()
 if m=='W8':cfg[cfg.index('HAT_ALLOC_MODE=0')]='HAT_ALLOC_MODE=1'
 if m=='BASE':cfg+=['BASE_MODE']
 files=(e/(('BASE' if m=='BASE' else 'SEHTAG')+'_CORE.lst')).read_text().split()+[folder+'/rib.v']
 (docs/(m+'.f')).write_text(' '.join(['-i',folder]+sum([['-d',z] for z in cfg],[])+['tb.v']+files)+'\n')

