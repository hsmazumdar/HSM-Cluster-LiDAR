# run_10m_benchmarks.ps1 - reproduce the 10M Iowa / 11.6M San Francisco benchmarks.
# Called by 05_Run_10M_Benchmarks.bat.
# Outputs go to reproduced_results\ so the published tables in results\ are never overwritten.
#   05_Run_10M_Benchmarks.bat            -> all jobs below (several hours on a laptop)
#   05_Run_10M_Benchmarks.bat quick      -> only ia_10m_C100 + sf_11m_C100 (seed 1, all methods)
param([string]$Mode = 'full')
. (Join-Path $PSScriptRoot '_common.ps1')
Write-Header "10M / 11.6M benchmarks ($Mode)"
$py = Get-PythonExe
if (-not $py) { Write-Host '[FAIL] Python 3 not found on PATH.'; exit 1 }
foreach ($d in @('ia_western_10m.bin', 'sf_waterfront_11m.bin')) {
    if (-not (Test-Path (Join-Path $RepoRoot "data\$d"))) {
        Write-Host "[FAIL] data\$d not found. Run 04_Download_USGS_3DEP_Data.bat first."
        exit 1
    }
}
$OUT = Join-Path $RepoRoot 'reproduced_results'
New-Item -ItemType Directory -Force $OUT | Out-Null
$bench = Join-Path $RepoRoot 'baselines\run_benchmark.py'

$jobs = @(
    @{ Name = 'ia_10m_C100'; Args = @('--dataset', 'ia', '--clusters', '100', '--seed', '1', '--methods', 'all', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') },
    @{ Name = 'sf_11m_C100'; Args = @('--dataset', 'sf', '--clusters', '100', '--seed', '1', '--methods', 'all', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') }
)
if ($Mode -ne 'quick') {
    $jobs += @(
        @{ Name = 'ia_10m_C100_seed2'; Args = @('--dataset', 'ia', '--clusters', '100', '--seed', '2', '--methods', 'hsm,minibatch_kmeans', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') },
        @{ Name = 'ia_10m_C100_seed3'; Args = @('--dataset', 'ia', '--clusters', '100', '--seed', '3', '--methods', 'hsm,minibatch_kmeans', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') },
        @{ Name = 'sf_11m_C100_seed2'; Args = @('--dataset', 'sf', '--clusters', '100', '--seed', '2', '--methods', 'hsm,minibatch_kmeans', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') },
        @{ Name = 'sf_11m_C100_seed3'; Args = @('--dataset', 'sf', '--clusters', '100', '--seed', '3', '--methods', 'hsm,minibatch_kmeans', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') },
        @{ Name = 'ia_10m_C500'; Args = @('--dataset', 'ia', '--clusters', '500', '--seed', '1', '--methods', 'all', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') },
        @{ Name = 'sf_11m_C500'; Args = @('--dataset', 'sf', '--clusters', '500', '--seed', '1', '--methods', 'all', '--hsm-iters', '0,1,3,10', '--halo-radii', '2,5') }
    )
}

$fail = 0
foreach ($j in $jobs) {
    $od = Join-Path $OUT $j.Name
    Write-Host ''
    Write-Host "--- $($j.Name)  ($(Get-Date -Format 'HH:mm:ss')) ---"
    $a = @($bench) + $j.Args + @('--out-dir', $od)
    $log = Join-Path $OUT "$($j.Name)_run.log"
    & $py @a 2>&1 | Tee-Object -FilePath $log | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host "[FAIL] $($j.Name) exit code $LASTEXITCODE"; $fail++ } else { Write-Host "[OK]   $($j.Name)" }
}

if ($Mode -ne 'quick') {
    Write-Host ''
    Write-Host '--- aggregate seeds (writes reproduced_results\multi_seed_summary.*) ---'
    & $py (Join-Path $RepoRoot 'baselines\aggregate_seeds.py') $OUT | Out-Host
    if ($LASTEXITCODE -ne 0) { $fail++ }
}
Write-Host ''
if ($fail -eq 0) { Write-Host "DONE. Reproduced tables are in $OUT (published tables remain in results\)."; exit 0 }
Write-Host "FINISHED WITH $fail failure(s)."
exit 1
