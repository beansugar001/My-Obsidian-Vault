# Offline replay only: invokes iverilog.exe and vvp.exe, no debugger tools.
$ErrorActionPreference='Stop'
$package=$PSScriptRoot
$ivl='D:/project/tools/iverilog-msys2-v12/ucrt64/bin'
$env:PATH=$ivl+[IO.Path]::PathSeparator+$env:PATH
$out=Join-Path $package ('replays/'+(Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
New-Item -ItemType Directory -Path $out -Force|Out-Null
$rtl=Join-Path $package 'reference_rtl_snapshot'
$tb=Join-Path $package 'sources/tb_boot_marker.sv'
Copy-Item -LiteralPath (Join-Path $package 'accepted_build/simulation.hex') -Destination (Join-Path $out 'simulation.hex')
$modules=@(foreach($area in @('core','utils')){
    Get-ChildItem -LiteralPath (Join-Path $rtl $area) -Filter '*.v' -File | Sort-Object FullName | Select-Object -ExpandProperty FullName
})
$compile=@('-g2012','-s','tb_boot_marker','-I',(Join-Path $rtl 'core'),'-o','marker.vvp',$tb)+$modules
@{scope='OFFLINE_ONLY';cwd=$out;compile_exe="$ivl/iverilog.exe";compile_args=$compile;run_exe="$ivl/vvp.exe";run_args=@('-n','marker.vvp','+anchor=114')}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $out 'commands.json') -Encoding utf8
Push-Location $out
try {
    & "$ivl/iverilog.exe" @compile 2>&1 | Tee-Object -FilePath 'compile.log'
    if($LASTEXITCODE -ne 0){throw 'VERILOG_COMPILE_FAILED'}
    & "$ivl/vvp.exe" '-n' 'marker.vvp' '+anchor=114' 2>&1 | Tee-Object -FilePath 'simulation.log'
    $rc=$LASTEXITCODE
    $log=Get-Content -LiteralPath 'simulation.log' -Raw
    if($rc -ne 0 -or ([regex]::Matches($log,'PASS:')).Count -ne 4){throw 'SIMULATION_ASSERTIONS_FAILED'}
    @{pass=$true;pass_count=4;hardware_access=$false;delay_variant=16;anchor_offset='0x114';simulation_hex_sha256=(Get-FileHash -LiteralPath 'simulation.hex').Hash;log_sha256=(Get-FileHash -LiteralPath 'simulation.log').Hash}|ConvertTo-Json|Set-Content -LiteralPath 'result.json' -Encoding utf8
    Write-Output "PASS_OFFLINE_REPLAY=$out"
} finally {Pop-Location}

