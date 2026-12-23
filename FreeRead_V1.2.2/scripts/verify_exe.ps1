param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Report)
$ErrorActionPreference = 'Stop'
$exePath = (Resolve-Path $Exe).Path
$reportPath = [IO.Path]::GetFullPath($Report)
if (Test-Path $reportPath) { Remove-Item $reportPath }
$env:FREEREAD_DATA = Join-Path $env:RUNNER_TEMP ("freeread-" + [guid]::NewGuid().ToString())
$p = Start-Process -FilePath $exePath -ArgumentList @('--self-test', ('"' + $reportPath + '"')) -PassThru
if (-not $p.WaitForExit(180000)) {
    Stop-Process -Id $p.Id -Force
    throw 'Frozen application self-test timed out'
}
$p.Refresh()
if (Test-Path $reportPath) { Get-Content $reportPath -Raw -Encoding UTF8 }
if ($p.ExitCode -ne 0 -or -not (Test-Path $reportPath)) {
    throw "Self-test failed: exit $($p.ExitCode)"
}
$result = Get-Content $reportPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $result.ok -or $result.samples.Count -lt 3 -or -not $result.api_sample.translation) {
    throw 'Self-test incomplete'
}
