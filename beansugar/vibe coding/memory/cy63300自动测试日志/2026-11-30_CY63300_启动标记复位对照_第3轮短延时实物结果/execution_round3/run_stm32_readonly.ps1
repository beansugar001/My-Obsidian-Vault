$ErrorActionPreference='Stop'
if(@(Get-Process -Name openocd -ErrorAction SilentlyContinue).Count){throw 'DEBUG_PROCESS_ACTIVE'}
$tool='D:/project/tools/xpack-openocd-0.12.0-7'
$tcl=(Join-Path $PSScriptRoot 'stm32_readonly.tcl').Replace('\','/')
$argsList=@('-s',"$tool/openocd/scripts",'-c','gdb port disabled','-c','telnet port disabled','-c','tcl port disabled','-f','interface/stlink.cfg','-c','transport select swd','-f','target/stm32f1x.cfg','-c','stm32f1x.cpu configure -event examine-end {}','-c','stm32f1x.cpu configure -work-area-size 0','-c',('source {'+$tcl+'}'))
@{exe="$tool/bin/openocd.exe";argv=$argsList;cwd=(Get-Location).Path;tcl_sha256=(Get-FileHash -LiteralPath $tcl).Hash}|ConvertTo-Json -Depth 4|Set-Content -LiteralPath "$PSScriptRoot/stm32_readonly_command.json" -Encoding utf8
& "$tool/bin/openocd.exe" @argsList 2>&1 | Tee-Object -FilePath "$PSScriptRoot/stm32_readonly.log"
$rc=$LASTEXITCODE
$log=Get-Content -LiteralPath "$PSScriptRoot/stm32_readonly.log" -Raw
$passed=($rc -eq 0 -and $log.Contains('STM32_STAGE1_COMPLETE PB8_FLOATING ADC1_IDLE CONFIG_UNCHANGED') -and !$log.Contains('STM32_STAGE1_ERROR') -and $log.Contains('STM32_PINS before PA0=1 PB8=1') -and $log.Contains('STM32_PINS after PA0=1 PB8=1'))
@{pass=$passed;exit_code=$rc;log_sha256=(Get-FileHash -LiteralPath "$PSScriptRoot/stm32_readonly.log").Hash}|ConvertTo-Json|Set-Content -LiteralPath "$PSScriptRoot/stm32_readonly_result.json" -Encoding utf8
if(!$passed){throw 'STM32_READONLY_BLOCKED'}
Write-Output 'PASS_STM32_READONLY'

