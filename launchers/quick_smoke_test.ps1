# quick_smoke_test.ps1 - 2-minute verification without downloading data (called by 02_Quick_Smoke_Test.bat)
. (Join-Path $PSScriptRoot '_common.ps1')
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$fail = 0
Write-Header 'HSM-Cluster LiDAR tiling - quick smoke test'
$py = Get-PythonExe
if (-not $py) { Write-Host '[FAIL] Python 3 not found on PATH.'; exit 1 }
if (-not (Test-Path $HsmExe)) { Write-Host "[FAIL] MazCluster.exe not found: $HsmExe"; exit 1 }

$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("hsm_smoke_" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Force $tmp | Out-Null
Write-Host "Temporary folder: $tmp"

# 1. Euclidean halo metric exactness vs brute force
Write-Host ''
Write-Host '[1/2] Halo metric exactness test (baselines\test_euclidean_halo.py) ...'
Push-Location (Join-Path $RepoRoot 'baselines')
$out = & $py 'test_euclidean_halo.py' 2>&1
$rc = $LASTEXITCODE
Pop-Location
$out | Select-Object -Last 3 | ForEach-Object { Write-Host "    $_" }
if ($rc -eq 0 -and ("$out" -match 'ALL EXACT')) { Write-Host '    [OK] halo metrics are exact' }
else { Write-Host "    [FAIL] halo test exit code $rc"; $fail++ }

# 2. MazCluster.exe on 20,000 synthetic points, twice, t = 0 (seeding only)
Write-Host ''
Write-Host '[2/2] MazCluster.exe: 20,000 synthetic points, C = 20, seed = 1, refine_iters = 0 (twice) ...'
foreach ($run in @('a', 'b')) {
    $args = @('--nodes', '20000', '--clusters', '20', '--seed', '1', '--refine_iters', '0',
              '--out_labels', "`"$(Join-Path $tmp "labels_$run.bin")`"",
              '--summary_json', "`"$(Join-Path $tmp "summary_$run.json")`"")
    $rc = Invoke-HsmExe $args
    if ($rc -ne 0) { Write-Host "    [FAIL] MazCluster.exe run $run exit code $rc"; $fail++ }
}
try {
    $sa = Get-Content (Join-Path $tmp 'summary_a.json') -Raw | ConvertFrom-Json
    $sb = Get-Content (Join-Path $tmp 'summary_b.json') -Raw | ConvertFrom-Json
    Write-Host ("    N={0}  clusters={1}  size_min={2}  size_max={3}  size_cv={4}  max/mean={5}  clustering={6} s" -f `
        $sa.N, $sa.clusters, $sa.size_min, $sa.size_max, $sa.size_cv, $sa.size_max_over_mean, $sa.clustering_s)
    if ([int]$sa.N -eq 20000 -and [int]$sa.clusters -eq 20 -and [double]$sa.size_cv -eq 0.0 -and [int]$sa.size_min -eq [int]$sa.size_max) {
        Write-Host '    [OK] exactly equal tile sizes at t = 0 (CV = 0.000)'
    } else { Write-Host '    [FAIL] expected N=20000, 20 clusters, CV = 0'; $fail++ }

    $ha = (Get-FileHash (Join-Path $tmp 'labels_a.bin') -Algorithm SHA256).Hash
    $hb = (Get-FileHash (Join-Path $tmp 'labels_b.bin') -Algorithm SHA256).Hash
    $lab = [System.IO.File]::ReadAllBytes((Join-Path $tmp 'labels_a.bin'))
    if ($lab.Length -ne 20000 * 4) { Write-Host "    [FAIL] labels file has $($lab.Length) bytes, expected 80000"; $fail++ }
    if ($ha -eq $hb) { Write-Host "    [OK] deterministic: both runs give identical labels (SHA256 $($ha.Substring(0,16))...)" }
    else { Write-Host '    [FAIL] repeated runs with the same seed differ'; $fail++ }
} catch {
    Write-Host "    [FAIL] could not read MazCluster output: $($_.Exception.Message)"; $fail++
}

Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
$sw.Stop()
Write-Host ''
if ($fail -eq 0) { Write-Host ("SMOKE TEST PASSED in {0:N1} s." -f $sw.Elapsed.TotalSeconds); exit 0 }
Write-Host ("SMOKE TEST FAILED: {0} problem(s) ({1:N1} s)." -f $fail, $sw.Elapsed.TotalSeconds); exit 1
