$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$env:PYTHONUTF8='1'
function Confirm-AESCommand { if ($LASTEXITCODE -ne 0){throw "Stage failed $LASTEXITCODE"} }
(Get-Content aes.c -Raw).Split('#define AES_BLOCKS')[0].Replace('#include "benchmark.h"','') | Set-Content repo.inc -Encoding ascii
node ref.js | Tee-Object reference.log
Confirm-AESCommand
gcc -O2 host.c -o host.exe
Confirm-AESCommand
./host.exe | Tee-Object host.log
Confirm-AESCommand
python run.py build 0 1 2 3
Confirm-AESCommand
python extra.py
Confirm-AESCommand
gcc -O3 check.c -o check.exe
Confirm-AESCommand
./check.exe | Tee-Object iss.log
Confirm-AESCommand
python compare.py
Confirm-AESCommand
python device.py gate
Confirm-AESCommand
