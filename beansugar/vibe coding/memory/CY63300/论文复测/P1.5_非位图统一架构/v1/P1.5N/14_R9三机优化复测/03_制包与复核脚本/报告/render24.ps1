param([string]$Name="review24")
$ErrorActionPreference='Stop'
$app=New-Object -ComObject Word.Application
try {
    $app.Visible=$false
    $app.DisplayAlerts=0
    $app.AutomationSecurity=3
    $report=$app.Documents.Open("$PSScriptRoot\$Name.docx",$false,$true,$false)
    $report.Repaginate()
    $report.ExportAsFixedFormat("$PSScriptRoot\$Name.pdf",17)
    $report.ComputeStatistics(2)
} finally {
    if ($report) { $report.Close(0) }
    $app.Quit()
}
