param([Parameter(Mandatory=$true)][string]$Exe)
$ErrorActionPreference = 'Stop'
$env:FREEREAD_DATA = Join-Path $env:RUNNER_TEMP ("freeread-service-" + [guid]::NewGuid().ToString())
$exePath = (Resolve-Path $Exe).Path
$proc = Start-Process -FilePath $exePath -ArgumentList '--no-browser' -PassThru
try {
    $base = 'http://127.0.0.1:8765'
    $tokenPath = Join-Path $env:FREEREAD_DATA 'access-token.txt'
    $ready = $false
    for ($i=0; $i -lt 90; $i++) {
        if ($proc.HasExited) { throw 'Local service exited too early' }
        if (Test-Path $tokenPath) {
            try {
                $headers = @{'X-FreeRead-Token' = (Get-Content $tokenPath -Raw).Trim()}
                $status = Invoke-RestMethod "$base/api/engine" -Headers $headers -TimeoutSec 2
                if ($status.ready) { $ready = $true; break }
            } catch { }
        }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw 'Local service did not automatically load model' }
    $body = @{text='Urban flooding threatens public safety.';academic=$false} | ConvertTo-Json
    $result = Invoke-RestMethod "$base/api/translate" -Method Post -ContentType 'application/json' -Headers $headers -Body $body -TimeoutSec 60
    if ($result.translation -notmatch '[\u3400-\u9fff]') { throw 'Local HTTP service did not return Chinese' }
    $result | ConvertTo-Json | Set-Content -Encoding UTF8 service-test.json
    Invoke-RestMethod "$base/api/quit" -Method Post -Headers $headers -TimeoutSec 5 | Out-Null
    if (-not $proc.WaitForExit(15000)) { throw 'Local service failed to quit' }
} finally {
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
    $log = Join-Path $env:FREEREAD_DATA 'freeread.log'
    if (Test-Path $log) { Get-Content $log -Tail 50 }
}
