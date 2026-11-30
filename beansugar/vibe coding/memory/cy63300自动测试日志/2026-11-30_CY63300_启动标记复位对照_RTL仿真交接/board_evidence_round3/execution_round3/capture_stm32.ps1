param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('cold','no_reset_control','manual','srst')]
    [string]$Stage
)
$ErrorActionPreference='Stop'
$tool='D:/project/tools/xpack-openocd-0.12.0-7'
$base=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$trace=Join-Path $PSScriptRoot ('trace_'+$Stage)
if(Test-Path -LiteralPath $trace){throw 'Capture stage already attempted'}
if(@(Get-Process -Name openocd -ErrorAction SilentlyContinue).Count){throw 'OpenOCD process already running'}
New-Item -ItemType Directory -Path $trace|Out-Null
$tcl=(Join-Path $base 'stm32_boot_capture.tcl').Replace('\','/')
$env:STM32_RAIL_STOP=(Join-Path $trace 'stop.capture').Replace('\','/')
$argsList=@('-s',"$tool/openocd/scripts",'-c','gdb port disabled','-c','telnet port disabled','-c','tcl port disabled','-f','interface/stlink.cfg','-c','transport select swd','-f','target/stm32f1x.cfg','-c','stm32f1x.cpu configure -event examine-end {}','-c','stm32f1x.cpu configure -work-area-size 0','-c',('source {'+$tcl+'}'))
@{exe="$tool/bin/openocd.exe";argv=$argsList;cwd=(Get-Location).Path;stage=$Stage;tcl_sha256=(Get-FileHash -LiteralPath $tcl).Hash;stop_file=$env:STM32_RAIL_STOP}|ConvertTo-Json|Set-Content -LiteralPath "$trace/command.json" -Encoding utf8
& "$tool/bin/openocd.exe" @argsList 2>&1|ForEach-Object{"$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff') $_"}|Tee-Object -FilePath "$trace/openocd.log"
$rc=$LASTEXITCODE
@{exit_code=$rc;log_sha256=(Get-FileHash -LiteralPath "$trace/openocd.log").Hash;ended_local=(Get-Date).ToString('s')}|ConvertTo-Json|Set-Content -LiteralPath "$trace/invocation_result.json" -Encoding utf8
exit $rc
