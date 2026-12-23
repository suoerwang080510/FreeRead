# Ship Microsoft app-local VC runtime DLLs from the runner's installed VS redist.
$ErrorActionPreference = 'Stop'
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) { throw 'Visual Studio locator missing' }
$vs = & $vswhere -latest -products '*' -property installationPath
if (-not $vs) { throw 'Visual C++ redistributable component not found' }
$crt = Get-ChildItem "$vs\VC\Redist\MSVC\*\x64\Microsoft.VC*.CRT" -Directory |
    Sort-Object FullName -Descending | Select-Object -First 1
if (-not $crt) { throw 'x64 app-local VC runtime not found' }
$dlls = @(Get-ChildItem $crt.FullName -Filter '*.dll' -File)
if (-not ($dlls.Name -contains 'vcruntime140.dll') -or -not ($dlls.Name -contains 'msvcp140.dll')) {
    throw 'Incomplete x64 C++ runtime'
}
foreach ($dll in $dlls) {
    Copy-Item $dll.FullName 'dist\FreeRead\' -Force
    Copy-Item $dll.FullName 'dist\FreeRead\_internal\' -Force
}
Write-Host "Staged VC runtime from $($crt.FullName)"
