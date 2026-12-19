# run_gpu_downstream.ps1 - reproduce the downstream GPU-batched tile benchmark on San Francisco C = 100.
# Called by 07_Run_GPU_Downstream.bat. Requires an NVIDIA GPU and a CUDA build of PyTorch.
# The saved label arrays (about 46 MB each) are not stored in the repository, so this script
# regenerates them with the same commands/seeds used for the paper, then runs the GPU pass.
# Output: reproduced_results\downstream_gpu_sf_11m\
. (Join-Path $PSScriptRoot '_common.ps1')
Write-Header 'Downstream GPU benchmark (San Francisco 11.6M, C = 100, 5 m halo)'
$py = Get-PythonExe
if (-not $py) { Write-Host '[FAIL] Python 3 not found on PATH.'; exit 1 }
$cuda = & $py -c "import torch; print(torch.cuda.is_available())" 2>$null
if ("$cuda".Trim() -ne 'True') {
    Write-Host '[FAIL] A CUDA-capable PyTorch build and an NVIDIA GPU are required.'
    Write-Host '       Install e.g.:  pip install torch --index-url https://download.pytorch.org/whl/cu130'
    Write-Host '       The published GPU results can be inspected in results\downstream_gpu_sf_11m\.'
    exit 1
}
if (-not (Test-Path (Join-Path $RepoRoot 'data\sf_waterfront_11m.bin'))) {
    Write-Host '[FAIL] data\sf_waterfront_11m.bin not found. Run 04_Download_USGS_3DEP_Data.bat first.'
    exit 1
}
$OUT = Join-Path $RepoRoot 'reproduced_results'
$bench = Join-Path $RepoRoot 'baselines\run_benchmark.py'

# Label source 1: HSM t = 0,1,3,10 and Mini-Batch K-Means, seed 2 (as in the published GPU run)
$d1 = Join-Path $OUT 'results\sf_11m_C100_seed2'
$need1 = @('hsm_t0', 'hsm_t1', 'hsm_t3', 'hsm_t10', 'minibatch_kmeans') | Where-Object { -not (Test-Path (Join-Path $d1 "labels_$_.bin")) }
if ($need1) {
    Write-Host 'Regenerating SF C=100 seed-2 labels (HSM t0/t1/t3/t10, Mini-Batch K-Means) ...'
    & $py $bench --dataset sf --clusters 100 --seed 2 --methods 'hsm,minibatch_kmeans' --hsm-iters '0,1,3,10' --halo-radii '2,5' --save-labels --out-dir $d1 | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host '[FAIL] label generation (seed 2) failed'; exit 1 }
} else { Write-Host "Using existing labels in $d1" }

# Label source 2: deterministic baselines, seed 1
$d2 = Join-Path $OUT 'results\sf_11m_C100_det_labels'
$need2 = @('chipper_alt_axis', 'hilbert_sfc', 'morton_sfc', 'quadtree') | Where-Object { -not (Test-Path (Join-Path $d2 "labels_$_.bin")) }
if ($need2) {
    Write-Host 'Regenerating SF C=100 deterministic baseline labels (chipper, Hilbert, Morton, quadtree) ...'
    & $py $bench --dataset sf --clusters 100 --seed 1 --methods 'chipper_alt_axis,hilbert_sfc,morton_sfc,quadtree' --halo-radii '2,5' --save-labels --out-dir $d2 | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host '[FAIL] label generation (deterministic) failed'; exit 1 }
} else { Write-Host "Using existing labels in $d2" }

$od = Join-Path $OUT 'downstream_gpu_sf_11m'
& $py (Join-Path $RepoRoot 'baselines\downstream_gpu_normals.py') --root $RepoRoot --labels-root $OUT --out-dir $od 2>&1 | Tee-Object -FilePath (Join-Path $OUT 'downstream_gpu_sf_11m_run.log') | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Host "[FAIL] GPU benchmark exit code $LASTEXITCODE"; exit $LASTEXITCODE }
Write-Host "DONE. Results in $od"
exit 0
