$ErrorActionPreference='Stop'
$src=(Get-Content "$PSScriptRoot\R8\resume\R8\tmp.txt").Trim()
$dir='D:\Temp\CY_R8_route_20261218B'
if(Get-CimInstance Win32_Process -Filter "Name='vivado.exe'"){throw 'Vivado already active'}
New-Item -ItemType Directory -Path $dir -ErrorAction Stop|Out-Null
foreach($file in 'phys.dcp','go.tcl','vivado.log','vivado.jou','pre.rpt','pre_util.rpt','pre.txt','fanout.rpt','congestion.rpt'){
 Copy-Item -LiteralPath "$src\$file" -Destination $dir
}
Rename-Item "$dir\vivado.log" previous.log
Rename-Item "$dir\vivado.jou" previous.jou
$h=(Get-FileHash "$src\phys.dcp").Hash
if((Get-FileHash "$dir\phys.dcp").Hash -ne $h){throw 'Hash mismatch'}
"$h $src\phys.dcp"|Set-Content "$dir\source.txt"
$s=[IO.File]::ReadAllText("$dir\go.tcl")
$s="set_param general.maxThreads 4`nopen_checkpoint phys.dcp`nputs R8_PHYS_OPEN_OK`n"+$s.Substring($s.IndexOf('proc nets'),$s.IndexOf('nets pre.txt')-$s.IndexOf('proc nets'))+$s.Substring($s.IndexOf('route_design -directive Explore'))
$s=$s.Replace('route_design -directive Explore',"route_design -directive Explore`nwrite_checkpoint route_finished.dcp")
$s|Set-Content "$dir\route.tcl" -Encoding ascii
@'
@echo off
cd /d "%~dp0"
echo %date% %time% > start.txt
call D:\Xilinx\Vivado\2022.2\bin\vivado.bat -mode batch -source route.tcl > console.log 2>&1
echo %errorlevel% > exit.txt
echo %date% %time% > end.txt
'@|Set-Content "$dir\route.cmd" -Encoding ascii
$start=New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}
$res=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="cmd.exe /d /c $dir\route.cmd";CurrentDirectory=$dir;ProcessStartupInformation=$start}
$res|Select-Object ReturnValue,ProcessId
if($res.ReturnValue -ne 0){throw 'Cannot launch'}
$res.ProcessId|Set-Content "$dir\wrapper.pid"
