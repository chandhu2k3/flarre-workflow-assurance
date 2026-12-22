$ErrorActionPreference = "Stop"
$Root = "C:\Users\bunny\DEV\random_projects\flarre-workflow-assurance\presentation"
$Pptx = Join-Path $Root "Flarre_Workflow_Assurance_Presentation.pptx"
$Pdf = Join-Path $Root "Flarre_Workflow_Assurance_Presentation.pdf"
$PowerPoint = New-Object -ComObject PowerPoint.Application
try {
    $Presentation = $PowerPoint.Presentations.Open($Pptx, $true, $false, $false)
    $Presentation.SaveAs($Pdf, 32)
    $Presentation.Close()
    Write-Host "Exported $Pdf"
}
finally {
    $PowerPoint.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($PowerPoint) | Out-Null
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
