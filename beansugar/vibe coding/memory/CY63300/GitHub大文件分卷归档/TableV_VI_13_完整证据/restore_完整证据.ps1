<#
.SYNOPSIS
    无损合并还原 完整证据.zip 并校验 SHA-256 与 ZIP 完整性。
.EXAMPLE
    .\restore_完整证据.ps1 -OutputPath "D:\temp\完整证据.zip"
.EXAMPLE
    .\restore_完整证据.ps1 -ToOriginal
#>
[CmdletBinding()]
param(
    [string]$OutputPath = "",
    [switch]$ToOriginal,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$MetaPath = Join-Path $ScriptDir "分卷元数据与校验清单.json"
$Meta = Get-Content -LiteralPath $MetaPath -Raw -Encoding UTF8 | ConvertFrom-Json

if ($ToOriginal) {
    $RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..\..\..\..\..")).Path
    $TargetPath = Join-Path $RepoRoot ($Meta.original_relative_path -replace "/", "\")
} elseif ($OutputPath -ne "") {
    $TargetPath = [System.IO.Path]::GetFullPath($OutputPath)
} else {
    $TargetPath = Join-Path $ScriptDir "restored_完整证据.zip"
}

if ((Test-Path -LiteralPath $TargetPath) -and (-not $Force)) {
    Write-Error "目标文件已存在：$TargetPath。如需覆盖请加 -Force，或使用 -OutputPath 指定新路径。"
    exit 1
}

Write-Host "步骤 1/3：校验分卷 SHA-256 ..."
$PartPaths = @()
foreach ($Part in $Meta.parts) {
    $PartPath = Join-Path $ScriptDir $Part.name
    if (-not (Test-Path -LiteralPath $PartPath)) {
        throw "缺少分卷文件：$PartPath"
    }
    $Hash = (Get-FileHash -LiteralPath $PartPath -Algorithm SHA256).Hash.ToLower()
    if ($Hash -ne $Part.sha256.ToLower()) {
        throw "分卷 SHA-256 校验失败：$($Part.name)"
    }
    Write-Host "  [OK] $($Part.name) ($($Part.bytes) bytes)"
    $PartPaths += $PartPath
}

Write-Host "步骤 2/3：合并分卷至 $TargetPath ..."
$ParentDir = Split-Path -Parent $TargetPath
if (-not (Test-Path -LiteralPath $ParentDir)) {
    New-Item -ItemType Directory -Path $ParentDir -Force | Out-Null
}
$TmpPath = "$TargetPath.restoring.tmp"
$OutStream = [System.IO.File]::Open($TmpPath, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write)
try {
    $Buffer = New-Object byte[] (4 * 1024 * 1024)
    foreach ($PartPath in $PartPaths) {
        $InStream = [System.IO.File]::OpenRead($PartPath)
        try {
            while (($Read = $InStream.Read($Buffer, 0, $Buffer.Length)) -gt 0) {
                $OutStream.Write($Buffer, 0, $Read)
            }
        } finally {
            $InStream.Dispose()
        }
    }
} finally {
    $OutStream.Dispose()
}

$MergedSize = (Get-Item -LiteralPath $TmpPath).Length
$MergedHash = (Get-FileHash -LiteralPath $TmpPath -Algorithm SHA256).Hash.ToLower()
if (($MergedSize -ne $Meta.original_bytes) -or ($MergedHash -ne $Meta.original_sha256.ToLower())) {
    Remove-Item -LiteralPath $TmpPath -Force -ErrorAction SilentlyContinue
    throw "合并结果与原始文件不一致！大小=$MergedSize，SHA256=$MergedHash"
}

Move-Item -LiteralPath $TmpPath -Destination $TargetPath -Force
Write-Host "  [OK] 合并完成，大小=$MergedSize bytes，SHA-256=$MergedHash"

Write-Host "步骤 3/3：校验 ZIP 完整性 ..."
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Zip = [System.IO.Compression.ZipFile]::OpenRead($TargetPath)
try {
    $EntryCount = $Zip.Entries.Count
    foreach ($Entry in $Zip.Entries) {
        $Stream = $Entry.Open()
        try {
            $Buf = New-Object byte[] 65536
            while ($Stream.Read($Buf, 0, $Buf.Length) -gt 0) {}
        } finally {
            $Stream.Dispose()
        }
    }
    Write-Host "  [OK] ZIP 完整性校验通过，共 $EntryCount 个条目全部可读。"
} finally {
    $Zip.Dispose()
}

Write-Host "`n还原与校验全部通过！"
