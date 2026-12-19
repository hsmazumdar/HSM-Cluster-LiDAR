$ErrorActionPreference = "Stop"
$BASE = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path   # repository root
$LOG = "$BASE\results\step2_driver.log"
function Log($msg) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg"
    Add-Content -Path $LOG -Value $line
}

Log "=== STEP 2 START ==="

$jobs = @(
    @{ Name="ia_10m_C100_seed2"; Args=@("--dataset","ia","--clusters","100","--seed","2","--methods","hsm,minibatch_kmeans","--hsm-iters","0,1,3,10","--halo-radii","2,5","--out-dir","$BASE\results\ia_10m_C100_seed2") },
    @{ Name="ia_10m_C100_seed3"; Args=@("--dataset","ia","--clusters","100","--seed","3","--methods","hsm,minibatch_kmeans","--hsm-iters","0,1,3,10","--halo-radii","2,5","--out-dir","$BASE\results\ia_10m_C100_seed3") },
    @{ Name="sf_11m_C100_seed2"; Args=@("--dataset","sf","--clusters","100","--seed","2","--methods","hsm,minibatch_kmeans","--hsm-iters","0,1,3,10","--halo-radii","2,5","--save-labels","--out-dir","$BASE\results\sf_11m_C100_seed2") },
    @{ Name="sf_11m_C100_seed3"; Args=@("--dataset","sf","--clusters","100","--seed","3","--methods","hsm,minibatch_kmeans","--hsm-iters","0,1,3,10","--halo-radii","2,5","--out-dir","$BASE\results\sf_11m_C100_seed3") },
    @{ Name="sf_11m_C100_det_labels"; Args=@("--dataset","sf","--clusters","100","--seed","1","--methods","chipper_alt_axis,hilbert_sfc,morton_sfc,quadtree","--halo-radii","2,5","--save-labels","--out-dir","$BASE\results\sf_11m_C100_det_labels") },
    @{ Name="ia_10m_C500"; Args=@("--dataset","ia","--clusters","500","--seed","1","--methods","all","--hsm-iters","0,1,3,10","--halo-radii","2,5","--out-dir","$BASE\results\ia_10m_C500") },
    @{ Name="sf_11m_C500"; Args=@("--dataset","sf","--clusters","500","--seed","1","--methods","all","--hsm-iters","0,1,3,10","--halo-radii","2,5","--out-dir","$BASE\results\sf_11m_C500") }
)

foreach ($j in $jobs) {
    $name = $j.Name
    $doneMarker = "$BASE\results\$name\benchmark_results.csv"
    if (Test-Path $doneMarker) {
        Log "SKIP $name (already has benchmark_results.csv)"
        continue
    }
    Log "START $name"
    $runLog = "$BASE\results\${name}_run.log"
    & python "$BASE\baselines\run_benchmark.py" @($j.Args) *> $runLog
    if ($LASTEXITCODE -ne 0) {
        Log "ERROR $name exited with code $LASTEXITCODE"
        exit $LASTEXITCODE
    }
    Log "DONE $name"
    if ($name -eq "sf_11m_C100_seed3") {
        Log "RUN aggregate_seeds.py"
        & python "$BASE\baselines\aggregate_seeds.py" *>> $LOG
    }
}

Log "RUN aggregate_seeds.py (final)"
& python "$BASE\baselines\aggregate_seeds.py" *>> $LOG
Log "=== STEP 2 COMPLETE ==="