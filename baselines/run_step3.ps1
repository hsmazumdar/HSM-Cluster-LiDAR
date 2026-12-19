$ErrorActionPreference = "Continue"
$BASE = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path   # repository root
$LOG = "$BASE\results\step3_driver.log"
function Log($msg) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg"
    Add-Content -Path $LOG -Value $line
}

Log "=== STEP 3 DRIVER INITIALIZED ==="

# Wait cleanly for Step 2 (PID 10908) if it is still running so we never run concurrent CPU benchmarks
$step2Proc = Get-Process -Id 10908 -ErrorAction SilentlyContinue
if ($step2Proc) {
    Log "WAITING for Step 2 driver (PID 10908) to finish..."
    while (Get-Process -Id 10908 -ErrorAction SilentlyContinue) {
        Start-Sleep -Seconds 15
    }
    Log "Step 2 driver (PID 10908) exited."
}

if (Test-Path "$BASE\results\step2_driver.log") {
    $s2tail = Get-Content "$BASE\results\step2_driver.log" -Tail 5
    if (-not ($s2tail -match "STEP 2 COMPLETE")) {
        Log "WARNING: step2_driver.log does not end with STEP 2 COMPLETE; proceeding with Step 3."
    }
}

Log "=== STEP 3 START ==="

$BIN = "$BASE\data\ia_western_50m.bin"
if (-not (Test-Path $BIN)) {
    Log "Checking Python deps (laspy, lazrs, pyproj) for EPT download..."
    $env:PYTHONPATH = ""
    & python -c "import laspy, lazrs, pyproj" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Log "Installing laspy[lazrs] and pyproj..."
        & python -m pip install -q "laspy[lazrs]" pyproj *>> "$BASE\results\ia_50m_build.log"
        if ($LASTEXITCODE -ne 0) {
            Log "ERROR pip install failed with code $LASTEXITCODE"
            exit $LASTEXITCODE
        }
        Log "Installed laspy[lazrs] and pyproj."
    }
    Log "START build_ia_50m.py"
    & python "$BASE\data\build_ia_50m.py" *> "$BASE\results\ia_50m_build.log"
    if ($LASTEXITCODE -ne 0) {
        Log "ERROR build_ia_50m.py exited with code $LASTEXITCODE"
        exit $LASTEXITCODE
    }
    Log "DONE build_ia_50m.py"
} else {
    Log "SKIP build_ia_50m.py ($BIN already exists)"
}

$hsmIters = "0,10"
Log "START ia_50m_C100 (clusters=100, hsm-iters=$hsmIters)"
$env:PYTHONPATH = ""
$benchArgs = @(
    "--dataset", $BIN,
    "--clusters", "100",
    "--seed", "1",
    "--methods", "all",
    "--hsm-iters", $hsmIters,
    "--halo-radii", "2,5",
    "--out-dir", "$BASE\results\ia_50m_C100"
)
& python "$BASE\baselines\run_benchmark.py" @benchArgs *> "$BASE\results\ia_50m_C100_run.log"
if ($LASTEXITCODE -ne 0) {
    Log "ERROR ia_50m_C100 exited with code $LASTEXITCODE"
    exit $LASTEXITCODE
}
Log "DONE ia_50m_C100"
Log "=== STEP 3 COMPLETE ==="
