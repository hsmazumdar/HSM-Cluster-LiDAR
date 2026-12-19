# run_50m_scaling.ps1 - reproduce the 51.5M Western Iowa scaling benchmark (C = 100).
# Called by 06_Run_50M_Scaling.bat. Output: reproduced_results\ia_50m_C100\
. (Join-Path $PSScriptRoot '_common.ps1')
Write-Header '51.5M Western Iowa scaling benchmark (C = 100)'
$py = Get-PythonExe
if (-not $py) { Write-Host '[FAIL] Python 3 not found on PATH.'; exit 1 }
$bin = Join-Path $RepoRoot 'data\ia_western_50m.bin'
if (-not (Test-Path $bin)) {
    Write-Host '[FAIL] data\ia_western_50m.bin not found. Run:  04_Download_USGS_3DEP_Data.bat 50m'
    exit 1
}
try {
    $ram = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB
    if ($ram -lt 12) { Write-Host ("[WARN] {0:N1} GB RAM; this run peaked near 6.4 GB in our tests." -f $ram) }
} catch { }
$OUT = Join-Path $RepoRoot 'reproduced_results'
New-Item -ItemType Directory -Force $OUT | Out-Null
$od = Join-Path $OUT 'ia_50m_C100'
$a = @((Join-Path $RepoRoot 'baselines\run_benchmark.py'), '--dataset', $bin, '--clusters', '100', '--seed', '1',
       '--methods', 'all', '--hsm-iters', '0,10', '--halo-radii', '2,5', '--out-dir', $od)
& $py @a 2>&1 | Tee-Object -FilePath (Join-Path $OUT 'ia_50m_C100_run.log') | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Host "[FAIL] exit code $LASTEXITCODE"; exit $LASTEXITCODE }
Write-Host "DONE. Results in $od"
exit 0
