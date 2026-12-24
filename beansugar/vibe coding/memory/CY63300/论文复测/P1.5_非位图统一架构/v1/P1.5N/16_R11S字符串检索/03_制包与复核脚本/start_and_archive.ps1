param([switch]$Recover)
$ErrorActionPreference='Stop'
$root='D:\sim\R11S'
$env:PYTHONUTF8='1'
$env:R6_BATCH='1'
$env:VIVADO_BIN='D:\Xilinx\Vivado\2022.2\bin'
if ((Get-PSDrive -Name D).Free -lt 2GB) {throw 'D drive needs at least 2 GiB free.'}
if (-not (Test-Path -LiteralPath "$root\01_START.cmd")) {throw 'R11S missing'}
# dispatch.py uses a nonblocking OS file lock. A leftover run.lock is not proof of an active job.
$entry=if($Recover){'03_RECOVER.cmd'}else{'01_START.cmd'}
$log='D:\sim\R11S_run_'+(Get-Date -Format 'yyyyMMdd_HHmmss')+'.log'
$env:TEMP=$root+'\work\temp'
$env:TMP=$env:TEMP
$env:TMPDIR=$env:TEMP
[void][IO.Directory]::CreateDirectory($env:TEMP)
$prior=@(Get-ChildItem "$root\RETURN" -Filter 'RETURN_R11S_*.zip' -File -ErrorAction SilentlyContinue|ForEach-Object {$_.Name})
$python=(Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
Push-Location -LiteralPath $root
try {
    & "$root\$entry" 2>&1 | Tee-Object -FilePath $log
    $simRc=$LASTEXITCODE
    $created=@(Get-ChildItem "$root\RETURN" -Filter 'RETURN_R11S_*.zip' -File|Where-Object {$prior -notcontains $_.Name})
    if ($created.Count -ne 1) {throw 'Expected one new return ZIP. Keep the log and use 04_COLLECT after the process exits.'}
    & $python -B "$PSScriptRoot\archive.py" $created[0].FullName $log
    if ($LASTEXITCODE -ne 0 -or $simRc -ne 0) {throw 'Not accepted as a full run. Inspect log and return ZIP.'}
} finally {Pop-Location}
