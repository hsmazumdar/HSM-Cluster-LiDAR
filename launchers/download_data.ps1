# download_data.ps1 - download the public USGS 3DEP pilot data and build the .bin point files.
# Called by 04_Download_USGS_3DEP_Data.bat.
#   04_Download_USGS_3DEP_Data.bat            -> Iowa 10M + San Francisco 11.6M
#   04_Download_USGS_3DEP_Data.bat all        -> also Western Iowa 51.5M
#   04_Download_USGS_3DEP_Data.bat 50m        -> only Western Iowa 51.5M
param([string]$Which = 'pilots')
. (Join-Path $PSScriptRoot '_common.ps1')
Write-Header "Download USGS 3DEP data ($Which)"
$py = Get-PythonExe
if (-not $py) { Write-Host '[FAIL] Python 3 not found on PATH.'; exit 1 }

& $py -c "import numpy, laspy, lazrs, pyproj" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing download dependencies: laspy[lazrs] pyproj ...'
    & $py -m pip install "laspy[lazrs]" pyproj | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host '[FAIL] pip install failed.'; exit 1 }
}
$free = Get-FreeGB $RepoRoot
if ($free -ge 0 -and $free -lt 3) { Write-Host "[WARN] Only $free GB free on this drive; the datasets need about 0.6 GB." }

$rc = Invoke-Native $py @((Join-Path $RepoRoot 'data\download_usgs_3dep.py'), '--which', $Which)
if ($rc -ne 0) { Write-Host "[FAIL] download/build exited with code $rc"; exit $rc }
Write-Host ''
Get-ChildItem (Join-Path $RepoRoot 'data') -Filter *.bin | ForEach-Object { Write-Host ("  {0,-24} {1,12:N0} bytes" -f $_.Name, $_.Length) }
Write-Host 'DATA READY.'
exit 0
